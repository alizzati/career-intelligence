from fastapi.testclient import TestClient
from types import SimpleNamespace

import app.main as main
from app.api.dependencies import get_workflow
from app.core.config import get_settings


class _ClosableProvider:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class _Client:
    def __init__(self):
        self.client = _ClosableProvider()


def test_app_lifespan_owns_reusable_workflow_and_closes_provider(monkeypatch):
    provider = _Client()
    monkeypatch.setattr(main, "build_llm_client", lambda: provider)
    app = main.create_app()

    with TestClient(app):
        workflow = next(iter(app.state.workflow_cache.values()))
        assert app.state.llm_client is provider
        settings = get_settings()
        request = SimpleNamespace(app=app)
        assert app.state.workflow_cache[(settings.max_revisions,)] is workflow
        assert get_workflow(request, settings, provider) is workflow
        # A second app instance has an independent cache and client boundary.
        another = main.create_app()
        assert another is not app

    assert provider.client.closed
    assert app.state.workflow_cache == {}
    assert app.state.llm_client is None
