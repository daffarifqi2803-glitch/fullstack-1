import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "knowledge_base.db"

SEED_ARTICLES = [
    {
        "title": "Getting Started with Northstar Workspace",
        "summary": "Quickstart guide for new team members to configure local tools, access sandboxed environments, and navigate internal docs.",
        "content": (
            "# Getting Started with Northstar Workspace\n\n"
            "Welcome to the simulated Northstar Labs environment. This guide covers the initial setup steps "
            "for engineers and product analysts.\n\n"
            "## 1. Local Environment\n"
            "- Clone the starter repository from the internal Git server.\n"
            "- Copy `.env.example` to `.env.local` (never commit secrets).\n"
            "- Run the health check endpoint at `/api/health` to verify connectivity.\n\n"
            "## 2. Finding Documentation\n"
            "Use the search bar and tag filters in this Knowledge Base to locate runbooks, API specs, and release checklists."
        ),
        "tags": ["onboarding", "workspace", "guide"],
        "status": "published",
        "author_name": "Alex Rivera",
    },
    {
        "title": "REST API Versioning & Error Conventions",
        "summary": "Standards for endpoint naming, HTTP status codes, and structured validation error payloads across internal services.",
        "content": (
            "# REST API Versioning & Error Conventions\n\n"
            "All internal services expose JSON APIs under `/api/`.\n\n"
            "## Status Codes\n"
            "- `200 OK` / `201 Created` for successful reads and writes.\n"
            "- `403 Forbidden` when the caller's role lacks permission for the operation.\n"
            "- `404 Not Found` when a requested resource ID does not exist.\n"
            "- `422 Unprocessable Entity` for schema or field validation failures.\n\n"
            "## Validation\n"
            "Always validate inputs on both the client UI and the server API boundary."
        ),
        "tags": ["api", "standards", "backend"],
        "status": "published",
        "author_name": "Samira Patel",
    },
    {
        "title": "SQLite Backup and Local Persistence Runbook",
        "summary": "Operational checklist for backing up local SQLite databases, verifying WAL mode, and testing record durability.",
        "content": (
            "# SQLite Backup and Local Persistence Runbook\n\n"
            "Our prototype services store synthetic records in SQLite for zero-config durability.\n\n"
            "## Verification Steps\n"
            "1. Ensure foreign keys are enabled (`PRAGMA foreign_keys = ON`).\n"
            "2. Create a point-in-time snapshot using `sqlite3 knowledge_base.db \".backup 'backup.db'\"`.\n"
            "3. Verify that records survive application restarts and browser refreshes."
        ),
        "tags": ["database", "sqlite", "runbook"],
        "status": "published",
        "author_name": "Jordan Kim",
    },
    {
        "title": "Role-Based Access Control Matrix",
        "summary": "Reference matrix defining Reader and Editor capabilities for knowledge base publishing workflows.",
        "content": (
            "# Role-Based Access Control Matrix\n\n"
            "To prevent accidental edits to published documentation, actions are scoped by role:\n\n"
            "- **Reader**: Search published articles, filter by tags, and read full content.\n"
            "- **Editor**: Create new articles, edit existing content, manage tags, publish/unpublish drafts, and delete records.\n\n"
            "Role checks are enforced on API endpoints via the `X-User-Role` header as well as in the UI."
        ),
        "tags": ["security", "rbac", "governance"],
        "status": "published",
        "author_name": "Morgan Lee",
    },
    {
        "title": "Incident Triage & Postmortem Template",
        "summary": "Structured template for documenting simulated service incidents, root cause timelines, and follow-up actions.",
        "content": (
            "# Incident Triage & Postmortem Template\n\n"
            "When a simulated service degrades, follow this blameless postmortem structure:\n\n"
            "- **Impact Summary**: Duration, affected endpoints, and user-facing symptoms.\n"
            "- **Timeline**: Key detection, mitigation, and resolution timestamps.\n"
            "- **Root Cause**: Underlying technical or process gap.\n"
            "- **Action Items**: Concrete tasks with owners and target dates."
        ),
        "tags": ["operations", "incident", "runbook"],
        "status": "published",
        "author_name": "Alex Rivera",
    },
    {
        "title": "Q4 Search Relevance Improvements (Draft)",
        "summary": "Internal working draft outlining upcoming tag weighting and fuzzy matching enhancements for the knowledge base.",
        "content": (
            "# Q4 Search Relevance Improvements (Draft)\n\n"
            "This draft proposes ranking title matches higher than body matches and adding tag synonym expansion.\n\n"
            "## Open Questions\n"
            "- Should archived articles appear in a separate tab?\n"
            "- How many tags should be displayed per card before collapsing?"
        ),
        "tags": ["search", "roadmap", "draft-notes"],
        "status": "draft",
        "author_name": "Samira Patel",
    },
]


def get_db_path() -> Path:
    env_path = os.environ.get("KB_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None, seed: bool = True) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                content TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('draft', 'published')),
                author_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS article_tags (
                article_id INTEGER NOT NULL,
                tag_id INTEGER NOT NULL,
                PRIMARY KEY (article_id, tag_id),
                FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE CASCADE,
                FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_articles_status ON articles(status);
            CREATE INDEX IF NOT EXISTS idx_tags_name ON tags(name);
            """
        )

        if seed:
            row = conn.execute("SELECT value FROM meta WHERE key = 'seeded'").fetchone()
            if row is None:
                seed_sample_articles(conn)
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES ('seeded', '1')"
                )


def seed_sample_articles(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for item in SEED_ARTICLES:
        cursor = conn.execute(
            """
            INSERT INTO articles (title, summary, content, status, author_name, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["title"],
                item["summary"],
                item["content"],
                item["status"],
                item["author_name"],
                now,
                now,
            ),
        )
        article_id = cursor.lastrowid
        sync_article_tags(conn, article_id, item["tags"])


def sync_article_tags(conn: sqlite3.Connection, article_id: int, tags: list[str]) -> None:
    conn.execute("DELETE FROM article_tags WHERE article_id = ?", (article_id,))
    for tag_name in tags:
        conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag_name,))
        tag_row = conn.execute("SELECT id FROM tags WHERE name = ?", (tag_name,)).fetchone()
        if tag_row:
            conn.execute(
                "INSERT OR IGNORE INTO article_tags (article_id, tag_id) VALUES (?, ?)",
                (article_id, tag_row["id"]),
            )
    # Clean up orphaned tags so tag filter list stays accurate
    conn.execute(
        "DELETE FROM tags WHERE id NOT IN (SELECT DISTINCT tag_id FROM article_tags)"
    )
