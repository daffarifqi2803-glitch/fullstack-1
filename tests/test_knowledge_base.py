import json
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import uvicorn

from app.database import init_db
from app.main import app

TEST_TOKEN = "test-verified-editor-jwt"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def request_json(
    base_url: str,
    method: str,
    path: str,
    body=None,
    role: str = "reader",
    token: str | None = None,
):
    url = f"{base_url}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"X-User-Role": role}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw) if raw else None


@pytest.fixture()
def live_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_kb.db"
    monkeypatch.setenv("STORAGE_BACKEND", "sqlite")
    monkeypatch.setenv("KB_DB_PATH", str(db_file))
    monkeypatch.setenv("TEST_EDITOR_TOKEN", TEST_TOKEN)
    init_db(db_file)

    port = _find_free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    for _ in range(40):
        try:
            code, _ = request_json(base_url, "GET", "/api/health")
            if code == 200:
                break
        except Exception:
            time.sleep(0.05)

    yield base_url, db_file

    server.should_exit = True
    thread.join(timeout=3)


def test_seeded_articles_and_role_auth_restrictions(live_server):
    base_url, _ = live_server

    code, articles = request_json(base_url, "GET", "/api/articles", role="reader")
    assert code == 200
    assert len(articles) == 5
    assert all(a["status"] == "published" for a in articles)

    # Reader cannot view drafts or create articles -> 403
    code, _ = request_json(base_url, "GET", "/api/articles?status=draft", role="reader")
    assert code == 403

    code, _ = request_json(
        base_url,
        "POST",
        "/api/articles",
        body={
            "title": "Blocked Reader Article",
            "summary": "This should be rejected by role check.",
            "content": "Readers are not permitted to create articles in the knowledge base.",
            "tags": ["security"],
            "status": "published",
            "author_name": "Alex Rivera",
        },
        role="reader",
    )
    assert code == 403

    # Editor without valid token -> 401 Unauthorized on drafts & writes
    code, _ = request_json(base_url, "GET", "/api/articles?status=draft", role="editor")
    assert code == 401

    code, _ = request_json(
        base_url,
        "POST",
        "/api/articles",
        body={
            "title": "Unauthenticated Editor Article",
            "summary": "Missing Bearer token must be rejected.",
            "content": "Editors must present a verified Supabase Auth token.",
            "tags": ["security"],
            "status": "published",
            "author_name": "Alex Rivera",
        },
        role="editor",
        token="invalid-token",
    )
    assert code == 401


def test_create_tagged_article_and_search_published_content(live_server):
    base_url, db_file = live_server

    payload = {
        "title": "Zero Trust Webhook Verification",
        "summary": "How Northstar services validate HMAC signatures on incoming simulated webhook events.",
        "content": "# Webhook Verification\n\nAlways verify `X-Signature-256` before processing payloads.",
        "tags": ["Security", "webhooks", "API"],
        "status": "published",
        "author_name": "Morgan Lee",
    }
    code, created = request_json(
        base_url,
        "POST",
        "/api/articles",
        body=payload,
        role="editor",
        token=TEST_TOKEN,
    )
    assert code == 201
    assert created["tags"] == ["api", "security", "webhooks"]

    # Search published content by keyword
    code, results = request_json(base_url, "GET", "/api/articles?q=HMAC", role="reader")
    assert code == 200
    assert len(results) == 1
    assert results[0]["id"] == created["id"]

    # Filter by tag
    code, tag_results = request_json(base_url, "GET", "/api/articles?tag=webhooks", role="reader")
    assert code == 200
    assert len(tag_results) == 1
    assert tag_results[0]["title"] == "Zero Trust Webhook Verification"

    # Simulate restart / reload
    init_db(db_file)
    code, after_reload = request_json(base_url, "GET", "/api/articles?q=HMAC", role="reader")
    assert code == 200
    assert len(after_reload) == 1


def test_invalid_inputs_are_rejected(live_server):
    base_url, _ = live_server

    bad_payload = {
        "title": "Hi",
        "summary": "Short",
        "content": "Too short",
        "tags": ["Invalid Tag!"],
        "status": "published",
        "author_name": "A",
    }
    code, err = request_json(
        base_url,
        "POST",
        "/api/articles",
        body=bad_payload,
        role="editor",
        token=TEST_TOKEN,
    )
    assert code == 422
    assert "detail" in err


def test_empty_state_persists_after_deleting_all_articles(live_server):
    base_url, db_file = live_server

    code, all_articles = request_json(
        base_url,
        "GET",
        "/api/articles?status=all",
        role="editor",
        token=TEST_TOKEN,
    )
    assert code == 200
    for art in all_articles:
        del_code, _ = request_json(
            base_url,
            "DELETE",
            f"/api/articles/{art['id']}",
            role="editor",
            token=TEST_TOKEN,
        )
        assert del_code == 204

    code, remaining = request_json(
        base_url,
        "GET",
        "/api/articles?status=all",
        role="editor",
        token=TEST_TOKEN,
    )
    assert code == 200
    assert remaining == []

    init_db(db_file)
    code, after_init = request_json(base_url, "GET", "/api/articles", role="reader")
    assert code == 200
    assert after_init == []
