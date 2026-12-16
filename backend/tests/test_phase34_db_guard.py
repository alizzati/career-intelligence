"""PHASE 3.4 (updated): offline tests for the separated database policies.

Normal application runtime must accept the intended runtime database
``career_intelligence_main``. Ablation/E2E execution must remain restricted to
``career_intelligence_e2e_test`` via experiment-level guards.

These tests never create a real engine, open a connection, execute SQL, or
contact an LLM/provider. All configuration values are synthetic.
"""
from types import SimpleNamespace

import pytest

from app.core import db

DB_ENV = (
    "CAREER_DB_URL", "CAREER_DB_HOST", "CAREER_DB_PORT", "CAREER_DB_NAME",
    "CAREER_DB_USER", "CAREER_DB_PASSWORD", "CAREER_E2E_ISOLATED_DB_OK",
)
SECRET = "phase34-synthetic-secret@:/#"
URL_SECRET = "phase34-url-secret-must-not-leak"
ISOLATED = "career_intelligence_e2e_test"
PROTECTED = db.PROTECTED_DATABASE  # == intended normal-runtime database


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


# --------------------------------------------------------------------------- #
# Normal runtime: career_intelligence_main is the intended database
# --------------------------------------------------------------------------- #
def test_main_name_is_accepted_for_normal_runtime_without_opening_a_connection(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_HOST", "localhost")
    monkeypatch.setenv("CAREER_DB_PORT", "5433")
    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    engine = db.get_engine()

    assert len(calls) == 1
    assert db._database_target(calls[0][0]) == PROTECTED
    assert calls[0][1] == {"pool_pre_ping": True, "future": True}
    assert engine.connect_calls == 0
    assert db.get_engine() is engine
    assert len(calls) == 1


def test_main_full_url_is_accepted_for_normal_runtime(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    # An experiment opt-in in the environment does not change normal-runtime policy.
    monkeypatch.setenv("CAREER_E2E_ISOLATED_DB_OK", ISOLATED)
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{URL_SECRET}@dbhost:5433/{PROTECTED}",
    )

    engine = db.get_engine()

    assert len(calls) == 1
    assert db._database_target(engine.url) == PROTECTED
    from sqlalchemy.engine import make_url

    assert URL_SECRET not in repr(make_url(engine.url))  # SQLAlchemy masks passwords in repr
    assert engine.connect_calls == 0


def test_lazy_proxy_and_session_entry_points_work_for_main_runtime(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    session_calls = []

    def fake_sessionmaker(*args, **kwargs):
        session_calls.append((args, kwargs))
        return lambda: "session-sentinel"

    monkeypatch.setattr(db, "sessionmaker", fake_sessionmaker)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    assert db._database_target(getattr(db.engine, "url")) == PROTECTED
    assert db.SessionLocal() == "session-sentinel"

    assert len(calls) == 1
    assert len(session_calls) == 1
    assert db._engine is not None


def test_isolated_name_is_accepted_without_opening_a_connection(monkeypatch):
    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_PASSWORD", SECRET)
    monkeypatch.setenv("CAREER_DB_HOST", "localhost")
    monkeypatch.setenv("CAREER_DB_PORT", "5433")
    monkeypatch.setenv("CAREER_DB_NAME", ISOLATED)

    engine = db.get_engine()

    assert len(calls) == 1
    assert db._database_target(calls[0][0]) == ISOLATED
    assert engine.connect_calls == 0
    assert db.engine.url == engine.url
    assert engine.connect_calls == 0


# --------------------------------------------------------------------------- #
# Experiment isolation: guards still reject the runtime database
# --------------------------------------------------------------------------- #
def test_experiment_helper_rejects_main_but_allows_isolated():
    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db._reject_protected_database(
            f"postgresql+psycopg2://u:p@dbhost:5433/{PROTECTED}"
        )
    with pytest.raises(db.DatabaseConfigurationError, match="protected database"):
        db.reject_protected_database(
            f"postgresql+psycopg2://u:p@dbhost:5433/{PROTECTED}"
        )
    db._reject_protected_database(f"postgresql+psycopg2://u:p@dbhost:5433/{ISOLATED}")


def test_runner_level_guard_still_rejects_protected_database(monkeypatch):
    from app.evaluation.runner import IsolationError, assert_isolated_database

    monkeypatch.setenv("CAREER_DB_NAME", PROTECTED)

    with pytest.raises(IsolationError, match="protected database"):
        assert_isolated_database()


def test_runner_level_guard_rejects_main_full_url_even_with_opt_in(monkeypatch):
    from app.evaluation.runner import IsolationError, assert_isolated_database

    monkeypatch.setenv("CAREER_E2E_ISOLATED_DB_OK", ISOLATED)
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{URL_SECRET}@dbhost:5433/{PROTECTED}",
    )

    with pytest.raises(IsolationError, match="protected database"):
        assert_isolated_database()


def test_batch_guard_rejects_main_engine_before_connect(monkeypatch):
    from app.evaluation import batch_runner as batch

    monkeypatch.setenv("CAREER_DB_NAME", batch.ALLOWED_DATABASE)
    monkeypatch.setenv("CAREER_DB_HOST", batch.ALLOWED_DATABASE_HOST)
    monkeypatch.setenv("CAREER_DB_PORT", str(batch.ALLOWED_DATABASE_PORT))
    monkeypatch.setenv(batch.DATABASE_OPT_IN, batch.ALLOWED_DATABASE)
    monkeypatch.delenv("CAREER_DB_URL", raising=False)

    class MainEngine:
        url = SimpleNamespace(host="localhost", database=PROTECTED, port=5433)

        def connect(self):
            raise AssertionError("experiment guard must reject main before connecting")

    with pytest.raises(batch.BatchSafetyError, match="loopback isolated e2e database"):
        batch._is_isolated_engine(MainEngine())


def test_disagreeing_url_and_name_are_rejected_before_engine_creation(monkeypatch):
    from app.evaluation.runner import IsolationError, assert_isolated_database

    calls = install_engine_recorder(monkeypatch)
    monkeypatch.setenv("CAREER_DB_NAME", ISOLATED)
    monkeypatch.setenv("CAREER_E2E_ISOLATED_DB_OK", ISOLATED)
    monkeypatch.setenv(
        "CAREER_DB_URL",
        f"postgresql+psycopg2://u:{URL_SECRET}@dbhost:5433/{PROTECTED}",
    )

    # Core configuration layer: no silent fallback from URL to NAME.
    with pytest.raises(db.DatabaseConfigurationError, match="disagree") as exc_info:
        db.get_engine()
    assert_no_secret_leak(exc_info)
    assert calls == []
    assert db._engine is None

    # Experiment layer: same conflict is an isolation failure.
    with pytest.raises(IsolationError, match="disagrees with the database named by CAREER_DB_URL"):
        assert_isolated_database()


# --------------------------------------------------------------------------- #
# Fail-closed configuration (unchanged)
# --------------------------------------------------------------------------- #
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
