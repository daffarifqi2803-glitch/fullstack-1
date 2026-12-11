from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.auth import sign_in_with_password, verify_editor_token
from app.config import get_storage_backend, load_dotenv
from app.database import get_connection, init_db, seed_sample_articles, sync_article_tags
from app.schemas import ArticleCreate, ArticleOut, ArticleUpdate, LoginRequest, TagOut
from app.supabase_store import SupabaseStore

load_dotenv()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    if get_storage_backend() == "sqlite":
        init_db()
    yield


app = FastAPI(
    title="Northstar Knowledge Base API",
    description="Standalone prototype for creating tagged articles and searching published content.",
    version="1.2.0",
    lifespan=lifespan,
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def get_current_role(
    x_user_role: str = Header(default="reader", alias="X-User-Role"),
) -> Literal["reader", "editor"]:
    role = x_user_role.strip().lower()
    if role not in ("reader", "editor"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid X-User-Role header. Must be 'reader' or 'editor'.",
        )
    return role  # type: ignore[return-value]


def require_editor(
    role: Literal["reader", "editor"] = Depends(get_current_role),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> dict:
    if role != "editor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Editor role is required to perform this action.",
        )
    return verify_editor_token(authorization)


def _verify_draft_or_all_access(
    status_filter: str,
    role: Literal["reader", "editor"],
    authorization: str | None,
) -> str | None:
    if status_filter == "published":
        return None
    if role != "editor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reader role can only search and view published articles.",
        )
    user = verify_editor_token(authorization)
    return user["token"]


def _row_to_article(conn, row) -> ArticleOut:
    tag_rows = conn.execute(
        """
        SELECT t.name
        FROM tags t
        JOIN article_tags at ON at.tag_id = t.id
        WHERE at.article_id = ?
        ORDER BY t.name ASC
        """,
        (row["id"],),
    ).fetchall()
    return ArticleOut(
        id=row["id"],
        title=row["title"],
        summary=row["summary"],
        content=row["content"],
        tags=[t["name"] for t in tag_rows],
        status=row["status"],
        author_name=row["author_name"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@app.get("/", include_in_schema=False)
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FileResponse(str(index_file))


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "northstar-knowledge-base",
        "storage": get_storage_backend(),
    }


@app.post("/api/auth/login")
def login_editor(payload: LoginRequest):
    return sign_in_with_password(payload.email.strip(), payload.password)


@app.get("/api/auth/me")
def get_editor_session(
    authorization: str | None = Header(default=None, alias="Authorization"),
):
    user = verify_editor_token(authorization)
    return {"id": user["id"], "email": user["email"]}


@app.get("/api/tags", response_model=list[TagOut])
def list_tags(
    status_filter: Literal["published", "draft", "all"] = Query(
        default="published", alias="status"
    ),
    role: Literal["reader", "editor"] = Depends(get_current_role),
    authorization: str | None = Header(default=None, alias="Authorization"),
):
    user_token = _verify_draft_or_all_access(status_filter, role, authorization)

    if get_storage_backend() == "supabase":
        return SupabaseStore(user_token=user_token).list_tags(status_filter)

    with get_connection() as conn:
        if status_filter == "all":
            rows = conn.execute(
                """
                SELECT t.name, COUNT(at.article_id) AS count
                FROM tags t
                JOIN article_tags at ON at.tag_id = t.id
                GROUP BY t.id, t.name
                ORDER BY count DESC, t.name ASC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT t.name, COUNT(at.article_id) AS count
                FROM tags t
                JOIN article_tags at ON at.tag_id = t.id
                JOIN articles a ON a.id = at.article_id
                WHERE a.status = ?
                GROUP BY t.id, t.name
                ORDER BY count DESC, t.name ASC
                """,
                (status_filter,),
            ).fetchall()

    return [TagOut(name=r["name"], count=r["count"]) for r in rows]


@app.get("/api/articles", response_model=list[ArticleOut])
def list_articles(
    q: str = Query(default="", max_length=120),
    tag: str = Query(default="", max_length=30),
    status_filter: Literal["published", "draft", "all"] = Query(
        default="published", alias="status"
    ),
    role: Literal["reader", "editor"] = Depends(get_current_role),
    authorization: str | None = Header(default=None, alias="Authorization"),
):
    user_token = _verify_draft_or_all_access(status_filter, role, authorization)

    if get_storage_backend() == "supabase":
        return SupabaseStore(user_token=user_token).list_articles(
            q=q, tag=tag, status_filter=status_filter
        )

    query_text = q.strip().lower()
    tag_text = tag.strip().lower()

    sql = """
        SELECT DISTINCT a.*
        FROM articles a
        LEFT JOIN article_tags at ON at.article_id = a.id
        LEFT JOIN tags t ON t.id = at.tag_id
        WHERE 1=1
    """
    params: list[object] = []

    if status_filter != "all":
        sql += " AND a.status = ?"
        params.append(status_filter)

    if tag_text:
        sql += """
            AND a.id IN (
                SELECT at2.article_id
                FROM article_tags at2
                JOIN tags t2 ON t2.id = at2.tag_id
                WHERE LOWER(t2.name) = ?
            )
        """
        params.append(tag_text)

    if query_text:
        like_term = f"%{query_text}%"
        sql += """
            AND (
                LOWER(a.title) LIKE ?
                OR LOWER(a.summary) LIKE ?
                OR LOWER(a.content) LIKE ?
                OR LOWER(a.author_name) LIKE ?
                OR LOWER(COALESCE(t.name, '')) LIKE ?
            )
        """
        params.extend([like_term, like_term, like_term, like_term, like_term])

    sql += " ORDER BY a.updated_at DESC, a.id DESC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [_row_to_article(conn, row) for row in rows]


@app.get("/api/articles/{article_id}", response_model=ArticleOut)
def get_article(
    article_id: int,
    role: Literal["reader", "editor"] = Depends(get_current_role),
    authorization: str | None = Header(default=None, alias="Authorization"),
):
    if get_storage_backend() == "supabase":
        user_token = None
        if role == "editor" and authorization:
            user_token = verify_editor_token(authorization)["token"]
        art = SupabaseStore(user_token=user_token).get_article(article_id, role=role)
        if art.status != "published":
            _verify_draft_or_all_access(art.status, role, authorization)
        return art

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Article not found.")
        if row["status"] != "published":
            _verify_draft_or_all_access(row["status"], role, authorization)
        return _row_to_article(conn, row)


@app.post(
    "/api/articles",
    response_model=ArticleOut,
    status_code=status.HTTP_201_CREATED,
)
def create_article(
    payload: ArticleCreate,
    editor: dict = Depends(require_editor),
):
    if get_storage_backend() == "supabase":
        return SupabaseStore(user_token=editor["token"]).create_article(payload)

    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO articles (title, summary, content, status, author_name, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.title,
                payload.summary,
                payload.content,
                payload.status,
                payload.author_name,
                now,
                now,
            ),
        )
        article_id = cursor.lastrowid
        sync_article_tags(conn, article_id, payload.tags)
        row = conn.execute(
            "SELECT * FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
        return _row_to_article(conn, row)


@app.patch(
    "/api/articles/{article_id}",
    response_model=ArticleOut,
)
def update_article(
    article_id: int,
    payload: ArticleUpdate,
    editor: dict = Depends(require_editor),
):
    if get_storage_backend() == "supabase":
        return SupabaseStore(user_token=editor["token"]).update_article(
            article_id, payload
        )

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided for update.",
        )

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Article not found.")

        new_title = updates.get("title", existing["title"])
        new_summary = updates.get("summary", existing["summary"])
        new_content = updates.get("content", existing["content"])
        new_status = updates.get("status", existing["status"])
        new_author = updates.get("author_name", existing["author_name"])
        now = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            UPDATE articles
            SET title = ?, summary = ?, content = ?, status = ?, author_name = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_title, new_summary, new_content, new_status, new_author, now, article_id),
        )

        if "tags" in updates and updates["tags"] is not None:
            sync_article_tags(conn, article_id, updates["tags"])

        row = conn.execute(
            "SELECT * FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
        return _row_to_article(conn, row)


@app.delete(
    "/api/articles/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_article(
    article_id: int,
    editor: dict = Depends(require_editor),
):
    if get_storage_backend() == "supabase":
        SupabaseStore(user_token=editor["token"]).delete_article(article_id)
        return None

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Article not found.")
        conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))
        conn.execute(
            "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM article_tags)"
        )
    return None


@app.post(
    "/api/seed/reset",
    response_model=list[ArticleOut],
)
def reset_seed_data(editor: dict = Depends(require_editor)):
    if get_storage_backend() == "supabase":
        return SupabaseStore(user_token=editor["token"]).reset_seed_data()

    with get_connection() as conn:
        conn.execute("DELETE FROM article_tags")
        conn.execute("DELETE FROM articles")
        conn.execute("DELETE FROM tags")
        seed_sample_articles(conn)
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('seeded', '1')"
        )
        rows = conn.execute(
            "SELECT * FROM articles ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        return [_row_to_article(conn, row) for row in rows]
