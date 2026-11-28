"""PHASE 3.4: offline tests for the core fail-closed database guard.

These tests never create a real engine, open a connection, execute SQL, or
contact an LLM/provider. All configuration values are synthetic.
"""
import pytest

from app.core import db

DB_ENV = (
    "CAREER_DB_URL", "CAREER_DB_HOST", "CAREER_DB_PORT", "CAREER_DB_NAME",
    "CAREER_DB_USER", "CAREER_DB_PASSWORD", "CAREER_E2E_ISOLATED_DB_OK",
)
SECRET = "phase34-synthetic-secret@:/#"
URL_SECRET = "phase34-url-secret-must-not-leak"
ISOLATED = "career_intelligence_e2e_test"
PROTECTED = db.PROTECTED_DATABASE


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in DB_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(db, "_load_env_file", lambda: None)
    monkeypatch.setattr(db, "_engine", None)


class RecordingEngine:
    """Engine stand-in that fails if any connection is attempted."""

    def __init__(self, url):
        self.url = url
        self.connect_calls = 0

    def connect(self):
        self.connect_calls += 1
        raise AssertionError("offline DB guard tests must never open a connection")


def install_engine_recorder(monkeypatch):
    calls = []

    def fake_create_engine(url, **kwargs):
        calls.append((url, kwargs))
        return RecordingEngine(url)

    monkeypatch.setattr(db, "create_engine", fake_create_engine)
    return calls


def assert_no_secret_leak(exc):
    message = str(exc.value)
    for secret in (SECRET, URL_SECRET):
        assert secret not in message
    assert "postgresql" not in message
    assert "://" not in message


def test_protected_name_is_rejected_before_engine_creation(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db.get_engine()

    assert calls == []
    assert db._engine is None


def test_protected_full_url_is_rejected_even_with_runner_opt_in(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_E2E_ISOLATED_DB_OK", ISOLATED)
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{URL_SECRET}@dbhost:5433/{PROTECTED}",
    )

    with pytest.raises(db.DatabaseConfigurationError) as exc_info:
        db.get_engine()

    assert_no_secret_leak(exc_info)
    assert PROTECTED in str(exc_info.value)
    assert calls == []
    assert db._engine is None


def test_direct_core_call_cannot_bypass_runner_level_protection(monkeypatch):
    """Calling the core layer directly is a runner bypass; it must still fail."""
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db.build_database_url()
    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db.SessionLocal()

    assert calls == []
    assert db._engine is None


def test_isolated_name_is_accepted_without_opening_a_connection(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_HOST", "localhost")
    monkeypatch.setenv("CAREER_DB_PORT", "5433")
    monkeypatch.setenv("CAREER_DB_NAME", ISOLATED)

    engine = db.get_engine()

    assert len(calls) == 1
    assert db._database_target(calls[0][0]) == ISOLATED
    assert calls[0][1] == {"pool_pre_ping": True, "future": True}
    assert engine.connect_calls == 0
    assert db.get_engine() is engine
    assert len(calls) == 1
    assert db.engine.url == engine.url
    assert engine.connect_calls == 0


@pytest.mark.parametrize(
    "configure",
    [
        pytest.param("malformed_url", id="malformed-url"),
        pytest.param("empty_name", id="empty-name"),
        pytest.param("url_without_database", id="url-without-database"),
    ],
)
def test_unidentifiable_target_fails_closed(monkeypatch, configure):
    calls = install_engine_recorder(monkeypatch)
    if configure == "malformed_url":
        monkeypatch.setenv("CAREER_DB_URL", f"not-a-url:{URL_SECRET}")
    elif configure == "empty_name":
        monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
        monkeypatch.setenv("CAREER_DB_NAME", "")
    else:
        monkeypatch.setenv("CAREER_DB_URL", f"postgresql+psycopg2://u:{URL_SECRET}@dbhost:5433")

    with pytest.raises(db.DatabaseConfigurationError, match="could not be safely determined") as exc_info:
        db.get_engine()

    assert_no_secret_leak(exc_info)
    assert calls == []
    assert db._engine is None


def test_missing_configuration_fails_closed_before_create_engine(monkeypatch):
    calls = install_engine_recorder(monkeypatch)

    with pytest.raises(db.DatabaseConfigurationError, match="CAREER_DB_PASSWORD"):
        db.get_engine()

    assert calls == []
    assert db._engine is None


def test_lazy_proxy_and_session_entry_points_do_not_bypass_guard(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    session_calls = []

    def forbidden_sessionmaker(*args, **kwargs):
        session_calls.append((args, kwargs))
        raise AssertionError("sessionmaker must not run for a protected target")

    monkeypatch.setattr(db, "sessionmaker", forbidden_sessionmaker)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db.SessionLocal()
    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        getattr(db.engine, "url")

    assert calls == []
    assert session_calls == []
    assert db._engine is None


def test_runner_level_guard_still_rejects_protected_database(monkeypatch):
    from app.evaluation.runner import IsolationError, assert_isolated_database

    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    with pytest.raises(IsolationError, match="protected database"):
        assert_isolated_database()


def test_disagreeing_url_never_falls_back_to_isolated_name(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_NAME", ISOLATED)
    monkeypatch.setenv("CAREER_E2E_ISOLATED_DB_OK", ISOLATED)
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{URL_SECRET}@dbhost:5433/{PROTECTED}",
    )

    with pytest.raises(db.DatabaseConfigurationError) as exc_info:
        db.get_engine()

    assert PROTECTED in str(exc_info.value)
    assert ISOLATED not in str(exc_info.value)
    assert_no_secret_leak(exc_info)
    assert calls == []
    assert db._engine is None
