"""Database engine management: lazy, configured only from the environment.

Two separate connection policies share this module:

* Normal application runtime (``build_database_url`` / ``get_engine``): connects
  to the configured runtime database, which is ``career_intelligence_main`` by
  default. It must never silently fall back to another database.
* Ablation / E2E experiments: restricted to ``career_intelligence_e2e_test`` by
  experiment-level guards (``app.evaluation.runner.assert_isolated_database``,
  ``app.evaluation.batch_runner`` and the scripts under ``scripts/``), which
  check the opt-in, the configured target, and the server-confirmed
  ``current_database()`` before any connection is used for experiment work.
  ``_reject_protected_database`` is preserved as an experiment-level helper for
  those callers; it is deliberately NOT applied to the normal runtime path.
"""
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
# Intended normal-runtime database (see backend/.env.example). Experiments must
# never target it; the experiment-level guards below enforce that separation.
DEFAULT_RUNTIME_DATABASE = "career_intelligence_main"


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
    """Experiment-level guard: refuse the protected runtime database.

    Only experiment/ablation callers invoke this (directly, or via their own
    isolated-database checks). The normal runtime path must not call it:
    ``career_intelligence_main`` is the intended application database.
    """
    if _database_target(url).casefold() == PROTECTED_DATABASE.casefold():
        raise DatabaseConfigurationError(
            f"Refusing to connect to the protected database {PROTECTED_DATABASE!r}."
        )


# Public alias for experiment callers that prefer an explicit name.
reject_protected_database = _reject_protected_database


_engine: Engine | None = None
_lock = threading.Lock()


def _load_env_file() -> None:
    if load_dotenv is not None:
        load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


def build_database_url() -> URL | str:
    """Build the normal-runtime database URL from the environment / backend/.env.

    Precedence: a non-empty CAREER_DB_URL wins over the individual parts, but
    only when it agrees with an explicitly set CAREER_DB_NAME (no silent
    fallback between databases). Process environment variables take precedence
    over backend/.env (``load_dotenv(..., override=False)``), which is the
    standard, intentional precedence.

    Password handling: CAREER_DB_PASSWORD must be set (to the real password, or
    to an explicitly empty value when the local PostgreSQL server is configured
    for passwordless/trust authentication). An unset variable is a configuration
    error with an actionable message; values are never echoed.
    """
    _load_env_file()
    full_url = os.environ.get("CAREER_DB_URL", "").strip()
    if full_url:
        target = _database_target(full_url)  # fail closed if unidentifiable/malformed
        configured_name = os.environ.get("CAREER_DB_NAME", "").strip()
        if configured_name and configured_name.casefold() != target.casefold():
            raise DatabaseConfigurationError(
                "CAREER_DB_URL and CAREER_DB_NAME disagree; refusing to connect. "
                "Unset one of them or make them name the same database "
                "(see backend/.env.example)."
            )
        return full_url
    password = os.environ.get("CAREER_DB_PASSWORD")
    if password is None:
        raise DatabaseConfigurationError(
            "Database is not configured: set CAREER_DB_URL, or set CAREER_DB_PASSWORD "
            "(optionally CAREER_DB_HOST, CAREER_DB_PORT, CAREER_DB_NAME, CAREER_DB_USER) "
            "in the environment or in backend/.env (see .env.example). "
            "If your local PostgreSQL server legitimately uses passwordless "
            "(trust) authentication, set CAREER_DB_PASSWORD to an empty value explicitly."
        )
    try:
        port = int(os.environ.get("CAREER_DB_PORT", "5433"))
    except ValueError:
        raise DatabaseConfigurationError("CAREER_DB_PORT must be an integer.") from None
    url = URL.create(
        "postgresql+psycopg2",
        username=os.environ.get("CAREER_DB_USER", "postgres"),
        # URL.create escapes special characters; empty means passwordless auth.
        password=password or None,
        host=os.environ.get("CAREER_DB_HOST", "localhost"),
        port=port,
        database=os.environ.get("CAREER_DB_NAME", DEFAULT_RUNTIME_DATABASE),
    )
    _database_target(url)  # fail closed if the resulting target is unidentifiable
    return url


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        with _lock:
            if _engine is None:
                # pool_pre_ping avoids stale-connection errors after idle periods.
                # build_database_url() validates the target is identifiable and
                # that CAREER_DB_URL / CAREER_DB_NAME agree. Experiment callers
                # must enforce isolated-database policy before calling get_engine();
                # the normal runtime intentionally allows career_intelligence_main.
                url = build_database_url()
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