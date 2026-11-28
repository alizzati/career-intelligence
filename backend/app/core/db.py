"""Database engine management: lazy, configured only from the environment."""
import os
import threading
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.orm import sessionmaker

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional here
    load_dotenv = None


class DatabaseConfigurationError(RuntimeError):
    """Required database settings are missing/invalid. Never contains secret values."""


PROTECTED_DATABASE = "career_intelligence_main"


def _database_target(url: URL | str) -> str:
    """Return only the database name; never echo credentials or the full URL."""
    try:
        database = make_url(url).database
    except Exception:
        raise DatabaseConfigurationError(
            "Database target could not be safely determined from the connection configuration; "
            "refusing to connect."
        ) from None
    if database is None or not str(database).strip():
        raise DatabaseConfigurationError(
            "Database target could not be safely determined from the connection configuration; "
            "refusing to connect."
        )
    return str(database).strip()


def _reject_protected_database(url: URL | str) -> None:
    if _database_target(url).casefold() == PROTECTED_DATABASE.casefold():
        raise DatabaseConfigurationError(
            f"Refusing to connect to the protected database {PROTECTED_DATABASE!r}."
        )


_engine: Engine | None = None
_lock = threading.Lock()


def _load_env_file() -> None:
    if load_dotenv is not None:
        load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


def build_database_url() -> URL | str:
    _load_env_file()
    full_url = os.environ.get("CAREER_DB_URL", "").strip()
    if full_url:
        _reject_protected_database(full_url)
        return full_url
    password = os.environ.get("CAREER_DB_PASSWORD", "")
    if not password:
        raise DatabaseConfigurationError(
            "Database is not configured: set CAREER_DB_URL, or set CAREER_DB_PASSWORD "
            "(optionally CAREER_DB_HOST, CAREER_DB_PORT, CAREER_DB_NAME, CAREER_DB_USER) "
            "in the environment or in backend/.env (see .env.example)."
        )
    try:
        port = int(os.environ.get("CAREER_DB_PORT", "5433"))
    except ValueError:
        raise DatabaseConfigurationError("CAREER_DB_PORT must be an integer.") from None
    url = URL.create(
        "postgresql+psycopg2",
        username=os.environ.get("CAREER_DB_USER", "postgres"),
        password=password,
        host=os.environ.get("CAREER_DB_HOST", "localhost"),
        port=port,
        database=os.environ.get("CAREER_DB_NAME", "career_intelligence"),
    )
    _reject_protected_database(url)
    return url


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        with _lock:
            if _engine is None:
                # pool_pre_ping avoids stale-connection errors after idle periods
                # Re-check the final target here so no engine can be created for a
                # protected or unidentifiable database, even if configuration is
                # assembled through another supported path.
                url = build_database_url()
                _reject_protected_database(url)
                _engine = create_engine(url, pool_pre_ping=True, future=True)
    return _engine


class _LazyEngine:
    """Keeps `from app.core.db import engine` working without connecting at import."""

    def __getattr__(self, name):
        return getattr(get_engine(), name)

    def __repr__(self) -> str:
        return "<LazyEngine>"


engine = _LazyEngine()


def SessionLocal():
    """Same call shape as before (returns a Session); nothing in the provided files uses it."""
    return sessionmaker(bind=get_engine(), future=True)()