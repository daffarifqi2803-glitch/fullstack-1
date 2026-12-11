import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from app.database import SEED_ARTICLES
from app.schemas import ArticleCreate, ArticleOut, ArticleUpdate, TagOut


class SupabaseStore:
    def __init__(self) -> None:
        self.base_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
        self.publishable_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
        self.secret_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()

    def _is_placeholder(self, value: str) -> bool:
        return (
            not value
            or value.endswith("...")
            or value.startswith("YOUR_")
            or "••••" in value
        )

    def _headers(self, write: bool = False) -> dict[str, str]:
        if not self.base_url:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="SUPABASE_URL is not configured.",
            )
        has_secret = not self._is_placeholder(self.secret_key)
        has_pub = not self._is_placeholder(self.publishable_key)

        if write and not has_secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "SUPABASE_SECRET_KEY in .env is missing or still a placeholder. "
                    "Paste your real secret key from Supabase Dashboard -> Project Settings -> API Keys."
                ),
            )

        key = self.secret_key if (write or has_secret) else self.publishable_key
        if not key or self._is_placeholder(key):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase API key is missing in .env.",
            )

        headers = {
            "apikey": key,
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        # Legacy JWT keys (anon/service_role) require Authorization: Bearer <jwt>;
        # new sb_publishable_* / sb_secret_* keys use the apikey header only.
        if key.count(".") == 2:
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        body: Any = None,
        write: bool = False,
    ) -> Any:
        url = f"{self.base_url}/rest/v1/{path.lstrip('/')}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            url, data=data, headers=self._headers(write=write), method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                detail = json.loads(raw)
            except Exception:
                detail = raw or str(exc)
            raise HTTPException(
                status_code=exc.code if exc.code >= 400 else 502,
                detail=f"Supabase error: {detail}",
            )
        except urllib.error.URLError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Cannot reach Supabase: {exc.reason}",
            )

    @staticmethod
    def _to_article_out(row: dict[str, Any]) -> ArticleOut:
        rel = row.get("article_tags") or []
        tags = sorted(
            {
                item["tags"]["name"]
                for item in rel
                if isinstance(item, dict) and item.get("tags") and item["tags"].get("name")
            }
        )
        return ArticleOut(
            id=row["id"],
            title=row.get("title") or "Untitled",
            summary=row.get("summary") or "",
            content=row.get("content") or "",
            tags=tags,
            status=row.get("status") or "published",
            author_name=row.get("author_name") or "Unknown",
            created_at=row.get("created_at") or "",
            updated_at=row.get("updated_at") or "",
        )

    def _sync_tags(self, article_id: int, tags: list[str]) -> None:
        self._request(
            "DELETE",
            f"article_tags?article_id=eq.{article_id}",
            write=True,
        )
        for tag_name in tags:
            existing = self._request(
                "GET",
                f"tags?select=id,name&name=eq.{urllib.parse.quote(tag_name)}",
                write=True,
            )
            if existing:
                tag_id = existing[0]["id"]
            else:
                created = self._request(
                    "POST",
                    "tags",
                    body={"name": tag_name},
                    write=True,
                )
                tag_id = created[0]["id"]
            self._request(
                "POST",
                "article_tags",
                body={"article_id": article_id, "tag_id": tag_id},
                write=True,
            )

    def list_articles(
        self, q: str, tag: str, status_filter: str
    ) -> list[ArticleOut]:
        params = ["select=*,article_tags(tags(name))", "order=updated_at.desc,id.desc"]
        if status_filter != "all":
            params.append(f"status=eq.{urllib.parse.quote(status_filter)}")

        rows = self._request(
            "GET",
            f"articles?{'&'.join(params)}",
            write=(status_filter != "published"),
        )
        articles = [self._to_article_out(r) for r in (rows or [])]

        query_text = q.strip().lower()
        tag_text = tag.strip().lower()

        if tag_text:
            articles = [a for a in articles if tag_text in a.tags]

        if query_text:
            articles = [
                a
                for a in articles
                if query_text in a.title.lower()
                or query_text in a.summary.lower()
                or query_text in a.content.lower()
                or query_text in a.author_name.lower()
                or any(query_text in t for t in a.tags)
            ]
        return articles

    def list_tags(self, status_filter: str) -> list[TagOut]:
        articles = self.list_articles(q="", tag="", status_filter=status_filter)
        counts: dict[str, int] = {}
        for art in articles:
            for t in art.tags:
                counts[t] = counts.get(t, 0) + 1
        return [
            TagOut(name=name, count=count)
            for name, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
        ]

    def get_article(self, article_id: int, role: str) -> ArticleOut:
        rows = self._request(
            "GET",
            f"articles?select=*,article_tags(tags(name))&id=eq.{article_id}",
            write=(role == "editor"),
        )
        if not rows:
            raise HTTPException(status_code=404, detail="Article not found.")
        art = self._to_article_out(rows[0])
        if art.status != "published" and role != "editor":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Reader role cannot access unpublished draft articles.",
            )
        return art

    def create_article(self, payload: ArticleCreate) -> ArticleOut:
        now = datetime.now(timezone.utc).isoformat()
        created = self._request(
            "POST",
            "articles",
            body={
                "title": payload.title,
                "summary": payload.summary,
                "content": payload.content,
                "status": payload.status,
                "author_name": payload.author_name,
                "created_at": now,
                "updated_at": now,
            },
            write=True,
        )
        article_id = created[0]["id"]
        self._sync_tags(article_id, payload.tags)
        return self.get_article(article_id, role="editor")

    def update_article(self, article_id: int, payload: ArticleUpdate) -> ArticleOut:
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one field must be provided for update.",
            )
        self.get_article(article_id, role="editor")
        tags = updates.pop("tags", None)
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._request(
            "PATCH",
            f"articles?id=eq.{article_id}",
            body=updates,
            write=True,
        )
        if tags is not None:
            self._sync_tags(article_id, tags)
        return self.get_article(article_id, role="editor")

    def delete_article(self, article_id: int) -> None:
        self.get_article(article_id, role="editor")
        self._request("DELETE", f"articles?id=eq.{article_id}", write=True)

    def reset_seed_data(self) -> list[ArticleOut]:
        existing = self.list_articles(q="", tag="", status_filter="all")
        for art in existing:
            self._request("DELETE", f"articles?id=eq.{art.id}", write=True)
        for item in SEED_ARTICLES:
            self.create_article(ArticleCreate(**item))
        return self.list_articles(q="", tag="", status_filter="all")
