import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(env_path: Path | None = None) -> None:
    path = env_path or (BASE_DIR / ".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get_storage_backend() -> str:
    mode = os.environ.get("STORAGE_BACKEND", "auto").strip().lower()
    if mode in ("sqlite", "supabase"):
        return mode
    has_supabase = bool(
        os.environ.get("SUPABASE_URL", "").strip()
        and (
            os.environ.get("SUPABASE_SECRET_KEY", "").strip()
            or os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
        )
    )
    return "supabase" if has_supabase else "sqlite"
