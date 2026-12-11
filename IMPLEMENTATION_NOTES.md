# Implementation Notes — Assessment FS-014 (Knowledge Base)

## 1. Approach & Architecture
To deliver a reliable, zero-config end-to-end prototype within a simulated environment (Northstar Labs), the application uses a unified fullstack architecture:

- **Backend API (`FastAPI`)**: Exposes RESTful endpoints (`/api/articles`, `/api/tags`, `/api/health`, `/api/seed/reset`) and serves the frontend static bundle from `/` so the entire app runs on a single origin with no CORS friction.
- **Relational Persistence (`SQLite`)**: Uses normalized tables (`articles`, `tags`, `article_tags`, and `meta`) with `PRAGMA foreign_keys = ON` and `ON DELETE CASCADE`. Tag cleanup automatically removes orphaned tags when articles are updated or deleted.
- **Frontend (`HTML/CSS/JS`)**: Implements a responsive master-detail workspace with live debounced search, clickable tag chips, a simulated `Reader` / `Editor` role switcher, a create/edit modal with tag preview, and safe DOM-based markdown rendering (preventing XSS).

## 2. Core Business Workflow & Role Restrictions
- **Create Tagged Articles**: In `Editor` mode, users can author articles with `title`, `author_name`, `status` (`published` or `draft`), `tags` (1–8 normalized tags), `summary`, and `content`.
- **Search Published Content**: In `Reader` mode (and `Published` tab in `Editor` mode), searches match across `title`, `summary`, `content`, `author_name`, and `tags` exclusively on `published` records.
- **Access Control**: Both UI controls and FastAPI route dependencies (`require_editor`, `get_current_role`) enforce permissions. `Reader` requests to `POST`, `PATCH`, `DELETE`, or `?status=draft` / `?status=all` return `403 Forbidden`.

## 3. Dual-Side Input Validation
- **Client-Side**: `validateFormClient()` in `static/app.js` checks field lengths and tag format (`^[a-z0-9][a-z0-9-]{0,28}[a-z0-9]$|^[a-z0-9]{2}$`) before submission.
- **Server-Side**: `app/schemas.py` enforces identical constraints via Pydantic v2 `Field` bounds and `normalize_and_validate_tags()`, returning `422 Unprocessable Entity` on invalid payloads.

## 4. Persistence & Empty State Handling
- A `meta` key (`seeded = '1'`) ensures sample synthetic records are inserted only on first initialization.
- If an editor deletes all articles, the empty state persists across page reloads and server restarts without unexpectedly re-seeding. A `Restore Samples` button (`POST /api/seed/reset`) is available for demo convenience.
- No real credentials or personal data are used anywhere in the codebase or seed records.

## 5. Verification Summary
- Automated integration tests (`tests/test_knowledge_base.py`) spin up a live Uvicorn server against a temporary SQLite database and verify:
  1. Initial synthetic seeding (5 published, 1 draft) and `Reader` access restrictions (`403` on drafts/mutations).
  2. Creating a tagged article as `Editor`, searching by keyword/tag as `Reader`, and persistence across `init_db` reload.
  3. Rejection of invalid inputs (`422`).
  4. Intentional empty-state persistence after deleting all articles.
