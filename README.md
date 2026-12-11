# Northstar Knowledge Base (Assessment FS-014)

A standalone fullstack knowledge base prototype for a simulated internal environment (**Northstar Labs**).  
Built to satisfy **Assessment FS-014**: **Create tagged articles and search published content**.

## Features
- **Tagged Article Creation & Management**: Create, edit, publish/unpublish (`draft` / `published`), and delete articles with normalized tags (`1–8` tags per article).
- **Published Content Search & Tag Filtering**: Instant search across article titles, summaries, body content, authors, and tags, combined with clickable tag filter chips.
- **Role-Based Access Control (Simulated)**:
  - **Reader**: Browse and search `published` articles only. Cannot view drafts or mutate records.
  - **Editor**: View drafts, create tagged articles, edit, publish/unpublish, delete, and restore sample records.
  - Enforced on both the UI and backend API (`X-User-Role` header).
- **Dual-Side Input Validation**: Client-side validation with inline field errors mirrored by strict Pydantic v2 validation (`422 Unprocessable Entity`) on the API.
- **SQLite Persistence & Empty State**: Relational schema (`articles`, `tags`, `article_tags`, `meta`) stored in `data/knowledge_base.db`. Preserves created, edited, and empty-state records across reloads.

## Tech Stack
- **Backend**: Python 3.13, FastAPI, Pydantic v2, Uvicorn
- **Database**: Supabase (Postgres + PostgREST + RLS) with SQLite fallback (`data/knowledge_base.db`)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript (served directly by FastAPI)
- **Testing**: Pytest (live HTTP + SQLite integration tests)

## Supabase Setup
1. Open your Supabase project Dashboard → **SQL Editor**, paste and run [supabase/schema.sql](supabase/schema.sql) to create `articles`, `tags`, `article_tags`, RLS policies, and synthetic seed rows.
2. Copy `.env.example` to `.env` (already created locally) and fill in `SUPABASE_SECRET_KEY` from **Project Settings → API Keys**:
   ```env
   STORAGE_BACKEND=supabase
   SUPABASE_URL=https://jpaksyedyviujgkvtgex.supabase.co
   SUPABASE_PUBLISHABLE_KEY=<your-publishable-key>
   SUPABASE_SECRET_KEY=<your-secret-key>
   ```
   *(If `STORAGE_BACKEND=sqlite`, the app runs offline against local SQLite.)*

## Quick Start

```powershell
cd c:\crearemindintern
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Then open: `http://127.0.0.1:8000`

### Fresh Setup (if cloning from GitHub)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Running Tests
```powershell
.\.venv\Scripts\pytest.exe -v
```

## Project Structure
- `app/main.py` — FastAPI application, RBAC dependency checks, REST endpoints, static file serving
- `app/database.py` — SQLite connection manager, relational schema, and synthetic seed data
- `app/schemas.py` — Pydantic v2 request/response models and tag normalization/validation
- `static/index.html`, `static/styles.css`, `static/app.js` — Responsive master-detail UI
- `tests/test_knowledge_base.py` — End-to-end API, RBAC, validation, and persistence tests
- `IMPLEMENTATION_NOTES.md` — Architecture, approach, and verification notes
- `Northstar_Knowledge_Base_Presentation.pptx` — Submission presentation deck
