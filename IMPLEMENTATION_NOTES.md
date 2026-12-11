# Implementation Notes — Assessment FS-014 (Knowledge Base)

## 1. Approach & Architecture
To deliver a narrow, end-to-end Help Center prototype (**Create tagged articles and search published content**), the application uses a single-origin fullstack architecture:

- **Backend API (`FastAPI`)**: Exposes REST endpoints (`/api/articles`, `/api/tags`, `/api/auth/login`, `/api/auth/me`, `/api/health`) and serves the frontend static bundle from `/`.
- **Database (`Supabase PostgreSQL` + `PostgREST` + `RLS`)**: `SupabaseStore` (`app/supabase_store.py`) reads and writes `public.articles` directly over HTTPS (`/rest/v1/articles`), storing `tags` as a PostgreSQL `text[]` array with a GIN index. Row Level Security (RLS) restricts `anon` to reading `published` articles and grants `authenticated` editors full CRUD access.
- **Automated Test Storage (`SQLite`)**: `app/database.py` provides an isolated SQLite backend used exclusively when `STORAGE_BACKEND=sqlite` during automated `pytest` integration runs, keeping tests fast and offline.
- **Frontend (`HTML/CSS/JS`)**: Implements a responsive master-detail Help Center UI (`static/index.html`, `static/styles.css`, `static/app.js`) with live debounced search, clickable `#tag` filter chips, conditional summary display (hidden when empty), and an Editor Sign-In modal.

## 2. Core Business Workflow & Role-Based Access
- **Search Published Content (`Reader`)**: Unauthenticated `Reader` requests use `SUPABASE_PUBLISHABLE_KEY` (`anon`) and return only `status = 'published'` articles. Attempting to query drafts (`?status=draft` or `?status=all`) or call write endpoints returns `403 Forbidden`.
- **Create & Manage Tagged Articles (`Editor`)**: Switching to `Editor` mode requires signing in via Supabase Auth (`POST /api/auth/login`). All write endpoints (`POST`, `PATCH`, `DELETE`, `POST /api/seed/reset`) and draft/all queries verify the `Authorization: Bearer <token>` header against Supabase Auth (`/auth/v1/user`), returning `401 Unauthorized` if missing or invalid.

## 3. Dual-Side Input Validation
- **Client-Side**: `validateFormClient()` in `static/app.js` validates `title` (3–120 chars), `content` (20–10,000 chars), `tags` (1–8 normalized lowercase alphanumeric/hyphen tags), optional `summary` (up to 300 chars), and `author_name` (2–60 chars) before submission.
- **Server-Side**: `app/schemas.py` enforces the same constraints via Pydantic v2 `Field` bounds and `normalize_and_validate_tags()`, returning `422 Unprocessable Entity` on invalid payloads.

## 4. Verification Summary
- Automated integration tests (`tests/test_knowledge_base.py`) launch a live Uvicorn server against a temporary SQLite database (`STORAGE_BACKEND=sqlite`) and verify:
  1. `Reader` access to published articles and `403` rejection on drafts/writes, plus `401` rejection on unauthenticated `Editor` requests.
  2. Creating a tagged article as an authenticated `Editor`, searching by keyword/tag as `Reader`, and persistence across reloads.
  3. Rejection of invalid inputs (`422`).
  4. Intentional empty-state persistence after deleting all articles.
