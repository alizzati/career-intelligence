"""Step 14.1: DB settings come only from the environment; no secrets in source."""
import re
from pathlib import Path

import pytest

from app.core import db

BACKEND = Path(__file__).resolve().parents[1]
DB_ENV = ("CAREER_DB_URL", "CAREER_DB_HOST", "CAREER_DB_PORT", "CAREER_DB_NAME",
          "CAREER_DB_USER", "CAREER_DB_PASSWORD")
SENTINEL = "pw-for-test-only@:/#"          # synthetic, special characters on purpose


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in DB_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(db, "_load_env_file", lambda: None)      # ignore a developer's real .env
    monkeypatch.setattr(db, "_engine", None)


def test_missing_configuration_fails_with_actionable_error():
    with pytest.raises(db.DatabaseConfigurationError, match="CAREER_DB_PASSWORD"):
        db.build_database_url()
    with pytest.raises(db.DatabaseConfigurationError, match="CAREER_DB_PASSWORD"):
        db.get_engine()


def test_importing_and_repr_of_engine_proxy_need_no_configuration():
    assert repr(db.engine) == "<LazyEngine>" and db._engine is None


def test_url_is_built_from_parts_and_password_is_not_exposed(monkeypatch):
    monkeypatch.setenv("CAREER_DB_PASSWORD", SENTINEL)
    monkeypatch.setenv("CAREER_DB_HOST", "dbhost")
    url = db.build_database_url()
    assert url.password == SENTINEL                      # special characters round-trip
    assert (url.host, url.port, url.database, url.username) == ("dbhost", 5433, "career_intelligence_main", "postgres")
    assert SENTINEL not in repr(url)


def test_full_url_override_is_returned_unchanged(monkeypatch):
    monkeypatch.setenv("CAREER_DB_URL", "postgresql+psycopg2://u:p@h:1/d")
    assert db.build_database_url() == "postgresql+psycopg2://u:p@h:1/d"


def test_invalid_port_error_does_not_leak_the_password(monkeypatch):
    monkeypatch.setenv("CAREER_DB_PASSWORD", SENTINEL)
    monkeypatch.setenv("CAREER_DB_PORT", "abc")
    with pytest.raises(db.DatabaseConfigurationError) as exc_info:
        db.build_database_url()
    assert SENTINEL not in str(exc_info.value)


def test_engine_is_created_lazily_once(monkeypatch):
    monkeypatch.setenv("CAREER_DB_PASSWORD", SENTINEL)
    first = db.get_engine()
    assert db.get_engine() is first and SENTINEL not in repr(first.url)


def test_no_credential_bearing_connection_url_in_application_sources():
    pattern = re.compile(r"://[^:/\s\"']+:[^@\s\"']+@")
    offenders = []
    for folder in ("app", "scripts"):
        for path in (BACKEND / folder).rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            if pattern.search(path.read_text(encoding="utf-8", errors="ignore")):
                offenders.append(str(path.relative_to(BACKEND)))
    assert offenders == [], f"credential-bearing URL literal found in: {offenders}"


def test_direct_main_database_name_is_accepted_for_normal_runtime(monkeypatch):
    # career_intelligence_main IS the intended runtime database; the normal
    # application configuration must accept it.
    monkeypatch.setenv("CAREER_DB_PASSWORD", SENTINEL)
    monkeypatch.setenv("CAREER_DB_NAME", "career_intelligence_main")
    url = db.build_database_url()
    assert url.database == "career_intelligence_main"
    assert SENTINEL not in repr(url)


def test_full_url_main_database_is_accepted_for_normal_runtime(monkeypatch):
    secret = "synthetic-password-for-test-only"
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{secret}@dbhost:5433/career_intelligence_main",
    )
    # Returned unchanged (normal runtime path); no credentials are echoed anywhere.
    assert db.build_database_url().endswith("/career_intelligence_main")


def test_experiment_helper_still_rejects_main_database():
    # The experiment-level guard is preserved for ablation/E2E callers; it is
    # simply no longer applied to the normal runtime path.
    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db._reject_protected_database("postgresql+psycopg2://u:p@dbhost:5433/career_intelligence_main")
    db._reject_protected_database("postgresql+psycopg2://u:p@dbhost:5433/career_intelligence_e2e_test")


def test_explicit_empty_password_builds_passwordless_url(monkeypatch):
    monkeypatch.setenv("CAREER_DB_PASSWORD", "")
    url = db.build_database_url()
    assert url.password is None
    assert url.database == "career_intelligence_main"


def test_conflicting_url_and_name_are_rejected_without_leaking_secret(monkeypatch):
    secret = "synthetic-password-must-not-leak"
    monkeypatch.setenv("CAREER_DB_NAME", "career_intelligence_e2e_test")
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{secret}@dbhost:5433/career_intelligence_main",
    )
    with pytest.raises(db.DatabaseConfigurationError, match="disagree") as exc_info:
        db.build_database_url()
    assert secret not in str(exc_info.value)
    assert "://" not in str(exc_info.value)


def test_isolated_database_url_is_allowed(monkeypatch):
    url = "postgresql+psycopg2://u:p@dbhost:5433/career_intelligence_e2e_test"
    monkeypatch.setenv("CAREER_DB_URL", url)
    assert db.build_database_url() == url


def test_missing_database_target_fails_closed(monkeypatch):
    monkeypatch.setenv("CAREER_DB_PASSWORD", SENTINEL)
    monkeypatch.setenv("CAREER_DB_NAME", "")
    with pytest.raises(db.DatabaseConfigurationError, match="could not be safely determined"):
        db.build_database_url()


def test_malformed_full_url_fails_closed_without_echoing_it(monkeypatch):
    secret = "synthetic-malformed-url-secret"
    monkeypatch.setenv("CAREER_DB_URL", f"not-a-url:{secret}")
    with pytest.raises(db.DatabaseConfigurationError) as exc_info:
        db.build_database_url()
    assert secret not in str(exc_info.value)


def test_main_url_creates_engine_for_normal_runtime(monkeypatch):
    calls = []

    class FakeEngine:
        def __init__(self, url):
            self.url = url

    def recording_create_engine(url, **kwargs):
        calls.append((url, kwargs))
        return FakeEngine(url)

    monkeypatch.setattr(db, "create_engine", recording_create_engine)
    monkeypatch.setenv(
        "CAREER_DB_URL",
        "postgresql+psycopg2://u:p@dbhost:5433/career_intelligence_main",
    )
    engine = db.get_engine()
    assert len(calls) == 1
    assert db._database_target(engine.url) == "career_intelligence_main"
    assert db._engine is engine