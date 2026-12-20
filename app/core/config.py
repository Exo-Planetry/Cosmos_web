import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
APP_VERSION = "5.1.0"
ENV = os.getenv("ENV", os.getenv("ENVIRONMENT", "development")).lower()


def normalize_database_url(raw_url: str) -> str:
    """Normalize Heroku/Render Postgres URLs for SQLAlchemy 2.x + psycopg v3."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'cosmos.db'}")
)

DB_POOL_SIZE = max(1, _int_env("DB_POOL_SIZE", 5))
DB_MAX_OVERFLOW = max(0, _int_env("DB_MAX_OVERFLOW", 5))
DB_POOL_TIMEOUT = max(5, _int_env("DB_POOL_TIMEOUT", 30))
DB_POOL_RECYCLE = max(60, _int_env("DB_POOL_RECYCLE", 1800))

_default_secret = "dev-only-insecure-secret-change-in-production"
SECRET = os.getenv("COSMOS_SECRET", "").strip() or _default_secret
if ENV == "production" and (SECRET == _default_secret or len(SECRET) < 32):
    raise RuntimeError(
        "COSMOS_SECRET must be set to a strong value (>= 32 chars) when ENV=production"
    )

MAX_UPLOAD_BYTES = _int_env("MAX_UPLOAD_BYTES", 20 * 1024 * 1024)
RATE_LIMIT_PER_MINUTE = _int_env("RATE_LIMIT_PER_MINUTE", 60)
CACHE_TTL_SECONDS = _int_env("CACHE_TTL_SECONDS", 900)
SUPABASE_MODELS_URL = os.getenv("SUPABASE_MODELS_URL", "").strip().rstrip("/")

_raw_cors = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
)
CORS_ORIGINS = [x.strip() for x in _raw_cors.split(",") if x.strip()]
