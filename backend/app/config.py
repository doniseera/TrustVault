from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def _load_env_file(env_path: Path) -> None:
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_env_file(PROJECT_ROOT / ".env")
_load_env_file(BASE_DIR / ".env")


def _normalize_database_url(raw_db_url: str) -> str:
    """Normalize local SQLite and Render PostgreSQL connection strings."""
    cleaned = raw_db_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned.removeprefix("postgres://")
    if cleaned.startswith("sqlite:///./"):
        rel_path = cleaned.removeprefix("sqlite:///./")
        db_path = (BASE_DIR / rel_path).resolve()
        return f"sqlite:///{db_path.as_posix()}"
    return cleaned


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self) -> None:
        self.secret_key: str = os.getenv(
            "SECRET_KEY", "trustvault-local-dev-secret-change-me"
        )
        self.algorithm: str = "HS256"
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120")
        )

        self.database_url: str = _normalize_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./trustvault.db")
        )

        raw_upload_dir = Path(os.getenv("UPLOAD_DIR", "./storage"))
        self.upload_dir: Path = (
            raw_upload_dir
            if raw_upload_dir.is_absolute()
            else (BASE_DIR / raw_upload_dir).resolve()
        )

        self.max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
        self.max_upload_size_bytes: int = self.max_upload_size_mb * 1024 * 1024

        raw_origins = os.getenv(
            "FRONTEND_ORIGIN",
            "https://trust-vault-doniseera.vercel.app,http://localhost:5173",
        )
        extra_origins = os.getenv("FRONTEND_ORIGINS", "")
        combined = ",".join(part for part in (raw_origins, extra_origins) if part)
        parsed = [o.strip().rstrip("/") for o in combined.split(",") if o.strip()]

        for default_origin in (
            "https://trust-vault-doniseera.vercel.app",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ):
            if default_origin not in parsed:
                parsed.append(default_origin)
        self.cors_origins: list[str] = parsed
        self.cors_origin_regex: str = os.getenv(
            "FRONTEND_ORIGIN_REGEX",
            r"^https://trust-vault-doniseera(?:-[a-z0-9-]+)?\.vercel\.app$",
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
