import logging

from fastapi import Depends, Request

from app.core.config import get_settings
from app.workflows.career_workflow import CareerWorkflow

logger = logging.getLogger(__name__)


def build_llm_client():
    """Reuses the existing GeminiClient; returns None if it cannot be constructed.
    Logs only the exception type."""
    try:
        from app.agents.llm_client import GeminiClient
        return GeminiClient()
    except Exception as exc:
        logger.warning("LLM client unavailable (%s).", type(exc).__name__)
        return None


def get_llm_client(request: Request):
    if hasattr(request.app.state, "llm_client"):
        return request.app.state.llm_client
    return build_llm_client()


def get_workflow(request: Request, settings=Depends(get_settings),
                 llm_client=Depends(get_llm_client)) -> CareerWorkflow:
    """Return the lifecycle-owned compiled workflow for this app configuration."""
    cache = getattr(request.app.state, "workflow_cache", None)
    if cache is None:
        cache = request.app.state.workflow_cache = {}
    key = (settings.max_revisions,)
    workflow = cache.get(key)
    if workflow is None:
        workflow = CareerWorkflow(llm_client=llm_client, max_revisions=settings.max_revisions)
        cache[key] = workflow
    return workflow
