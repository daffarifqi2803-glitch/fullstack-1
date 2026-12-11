# Northstar Knowledge Base Prototype (Assessment FS-014)

## Overview
Northstar Knowledge Base is a standalone fullstack prototype for a simulated internal documentation portal (**Create tagged articles and search published content**). It provides a responsive master-detail web UI served by a FastAPI backend, dual storage support for **Supabase (PostgreSQL + PostgREST + Auth + RLS)** and local **SQLite**, dual-side input validation, and role-based access control (`Reader` vs. `Editor`).

## Approach
- **Single-Origin Fullstack**: FastAPI serves both the REST API (`/api/*`) and the static frontend (`/`, `/static/*`) from one server to avoid CORS complexity and keep local execution to a single command.
- **Pluggable Storage Backend**: `app/config.py` reads `.env` and routes requests via `STORAGE_BACKEND` (`supabase`, `sqlite`, or `auto`):
  - `SupabaseStore` (`app/supabase_store.py`) communicates with Supabase PostgREST (`/rest/v1/articles`), reading and writing `tags` directly as a PostgreSQL `text[]` array.
  - `app/database.py` provides an offline SQLite relational store (`articles`, `tags`, `article_tags`, `meta`) for local development and automated `pytest` runs.
- **Role & Token Enforcement**:
  - `Reader` mode queries only `status = 'published'` records.
  - `Editor` mode requires signing in with a Supabase Auth email/password (`POST /api/auth/login`). Every write (`POST`, `PATCH`, `DELETE`, `POST /api/seed/reset`) and draft/all query (`?status=draft`, `?status=all`, or unpublished `GET /api/articles/{id}`) verifies the `Authorization: Bearer <token>` header against Supabase Auth (`/auth/v1/user`) in `app/auth.py`.

## Tools & Stack
- **Backend**: Python 3.13, FastAPI, Pydantic v2, Uvicorn
- **Database & Auth**: Supabase (PostgreSQL, PostgREST, Supabase Auth, Row Level Security) and SQLite3 (offline fallback/tests)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript (`static/index.html`, `static/styles.css`, `static/app.js`)
- **Testing & Presentation**: Pytest (`tests/test_knowledge_base.py`), `python-pptx` (`scripts/generate_presentation.py`)

## Key Features
- **Search Published Content & Tag Filtering**: Live debounced search across `title`, `summary`, `content`, `author_name`, and `tags`, combined with clickable `#tag` filter chips (`GET /api/articles`, `GET /api/tags`).
- **Tagged Article Authoring**: Authenticated Editors can create, edit, publish/unpublish (`published` / `draft`), and delete articles with 1–8 normalized tags (`^[a-z0-9][a-z0-9-]{0,28}[a-z0-9]$|^[a-z0-9]{2}$`).
- **Conditional Summary Display**: Both list cards and the article detail pane automatically hide the summary box when an article has no summary (`null` or empty string).
- **Dual-Side Input Validation**: Client-side validation in `validateFormClient()` (`static/app.js`) mirrors Pydantic v2 rules in `app/schemas.py` (`422 Unprocessable Entity` on invalid payloads).
- **Role-Based Access Control**:
  - `Reader` requests to drafts or write endpoints return `403 Forbidden`.
  - `Editor` requests without a valid Bearer token return `401 Unauthorized`.
- **Empty State & Persistence**: Intentional empty states (0 matching results or all articles deleted) render clear recovery actions and persist across reloads.

## Database SQL with RLS (Supabase)
Run `supabase/schema.sql` in **Supabase Dashboard → SQL Editor**:

```sql
CREATE TABLE IF NOT EXISTS public.articles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags TEXT[] NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS summary TEXT;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS author_name TEXT NOT NULL DEFAULT 'Alex Rivera';
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE public.articles ALTER COLUMN tags SET DEFAULT '{}';

CREATE INDEX IF NOT EXISTS idx_articles_status ON public.articles(status);
CREATE INDEX IF NOT EXISTS idx_articles_tags ON public.articles USING GIN (tags);

GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT SELECT ON public.articles TO anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.articles TO authenticated;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO authenticated;

ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Public can read published articles" ON public.articles;
CREATE POLICY "Public can read published articles"
    ON public.articles FOR SELECT
    TO anon, authenticated
    USING (status = 'published');

DROP POLICY IF EXISTS "Authenticated editors can read all articles" ON public.articles;
CREATE POLICY "Authenticated editors can read all articles"
    ON public.articles FOR SELECT
    TO authenticated
    USING (true);

DROP POLICY IF EXISTS "Authenticated editors can insert articles" ON public.articles;
CREATE POLICY "Authenticated editors can insert articles"
    ON public.articles FOR INSERT
    TO authenticated
    WITH CHECK (true);

DROP POLICY IF EXISTS "Authenticated editors can update articles" ON public.articles;
CREATE POLICY "Authenticated editors can update articles"
    ON public.articles FOR UPDATE
    TO authenticated
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS "Authenticated editors can delete articles" ON public.articles;
CREATE POLICY "Authenticated editors can delete articles"
    ON public.articles FOR DELETE
    TO authenticated
    USING (true);
```

## Setup Steps
1. **Create and activate a Python virtual environment, then install dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Configure environment variables**:
   Copy `.env.example` to `.env` and fill in your Supabase URL and publishable key (leave `SUPABASE_SECRET_KEY` empty since Editor writes authenticate using the signed-in user's JWT under RLS):
   ```env
   STORAGE_BACKEND=supabase
   SUPABASE_URL=https://your-project-ref.supabase.co
   SUPABASE_PUBLISHABLE_KEY=your-supabase-publishable-key
   SUPABASE_SECRET_KEY=
   ```
   *(Set `STORAGE_BACKEND=sqlite` to run completely offline against `data/knowledge_base.db`.)*
3. **Prepare Supabase**:
   - Run the SQL above (or `supabase/schema.sql`) in **Supabase Dashboard → SQL Editor**.
   - In **Supabase Dashboard → Authentication → Sign In / Providers**, disable public sign-ups (**Allow new users to sign up** = OFF) so only invited/admin-created Editors can sign in.
   - Create an Editor user manually in **Supabase Dashboard → Authentication → Users**.

## How to Run
Start the FastAPI server:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
Open `http://127.0.0.1:8000` in your browser (or check `http://127.0.0.1:8000/api/health` to confirm `"storage": "supabase"`).

## Verification & Test Results Checklist
Run the automated integration suite (`tests/test_knowledge_base.py`, which runs a live Uvicorn server against a temporary SQLite database):
```powershell
.\.venv\Scripts\pytest.exe -v
```

Observed results (`4 passed`):
- [x] `test_seeded_articles_and_role_auth_restrictions` — Verifies 5 seeded published articles are readable in `Reader` mode, `Reader` gets `403` on drafts/writes, and unauthenticated `Editor` requests without a valid Bearer token get `401`.
- [x] `test_create_tagged_article_and_search_published_content` — Verifies an authenticated `Editor` can create a tagged published article (`201`), tags are normalized, `Reader` search (`?q=`) and tag filtering (`?tag=`) return the record, and the record persists across `init_db` reload.
- [x] `test_invalid_inputs_are_rejected` — Verifies invalid title, summary, content, author, and tag formats are rejected with `422`.
- [x] `test_empty_state_persists_after_deleting_all_articles` — Verifies deleting all articles leaves an empty list (`[]`) that persists across `init_db` reload without re-seeding.

Manual UI verification checklist:
- [ ] Open `http://127.0.0.1:8000` in `Reader` mode and confirm published articles, `#tag` pills, and tag filter chips appear (with summary hidden when empty).
- [ ] Search by keyword and click a tag chip to filter published articles.
- [ ] Switch to `Editor` mode, sign in via the Supabase Auth modal, create/edit/publish/delete an article, and refresh the browser to confirm persistence.
