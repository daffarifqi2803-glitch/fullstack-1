import json
import os
import urllib.error
import urllib.request
from typing import Any

from fastapi import HTTPException, status

from app.config import get_storage_backend


def _get_supabase_auth_config() -> tuple[str, str]:
    base_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    pub_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    if not base_url or not pub_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be configured for Auth.",
        )
    return base_url, pub_key


def sign_in_with_password(email: str, password: str) -> dict[str, Any]:
    base_url, pub_key = _get_supabase_auth_config()
    url = f"{base_url}/auth/v1/token?grant_type=password"
    payload = json.dumps({"email": email, "password": password}).encode("utf-8")
    headers = {
        "apikey": pub_key,
        "Content-Type": "application/json",
    }
    if pub_key.count(".") == 2:
        headers["Authorization"] = f"Bearer {pub_key}"

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "access_token": data["access_token"],
                "user": {
                    "id": data.get("user", {}).get("id"),
                    "email": data.get("user", {}).get("email"),
                },
            }
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            err = json.loads(raw)
            msg = err.get("error_description") or err.get("msg") or "Invalid login credentials."
        except Exception:
            msg = "Invalid login credentials."
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
    except urllib.error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Cannot reach Supabase Auth: {exc.reason}",
        )


def verify_editor_token(authorization: str | None) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Supabase Auth login is required for Editor access.",
        )

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer token.",
        )

    # Allow offline pytest verification when STORAGE_BACKEND=sqlite
    if get_storage_backend() == "sqlite":
        expected = os.environ.get("TEST_EDITOR_TOKEN", "").strip()
        if expected and token == expected:
            return {"id": "test-editor", "email": "editor@northstar.local", "token": token}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Editor token.",
        )

    base_url, pub_key = _get_supabase_auth_config()
    url = f"{base_url}/auth/v1/user"
    req = urllib.request.Request(
        url,
        headers={
            "apikey": pub_key,
            "Authorization": f"Bearer {token}",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            user = json.loads(resp.read().decode("utf-8"))
            return {"id": user.get("id"), "email": user.get("email"), "token": token}
    except urllib.error.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Supabase Auth session. Please sign in again.",
        )
    except urllib.error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Cannot verify token with Supabase Auth: {exc.reason}",
        )
