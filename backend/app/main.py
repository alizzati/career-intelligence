import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.boundary import (
    BodySizeLimitMiddleware, LocalDevelopmentBoundaryMiddleware, request_limit_for,
)
from app.api.errors import install_error_handlers
from app.api.routes import analysis, careers, health, users
from app.api.dependencies import build_llm_client
from app.core.config import get_settings
from app.workflows.career_workflow import CareerWorkflow

logger = logging.getLogger(__name__)

DESCRIPTION = (
    "DEVELOPMENT PROTOTYPE - NOT production-ready. There is no authentication, authorization, "
    "user-ownership check, or rate limiting: any permitted caller can analyze or write to any "
    "user_id. Analysis endpoints are served only when CAREER_API_ACKNOWLEDGE_NO_AUTH=true and, by "
    "default, only to loopback clients. Run behind 127.0.0.1 only."
)


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Own the provider client and compiled API workflow for this app instance."""
        app.state.llm_client = build_llm_client()
        app.state.workflow_cache = {}
        try:
            settings = get_settings()
            app.state.workflow_cache[(settings.max_revisions,)] = CareerWorkflow(
                llm_client=app.state.llm_client,
                max_revisions=settings.max_revisions,
            )
            yield
        finally:
            client = getattr(app.state.llm_client, "client", None)
            close = getattr(client, "close", None)
            try:
                if callable(close):
                    close()
            finally:
                app.state.workflow_cache.clear()
                app.state.llm_client = None

    app = FastAPI(title="Career Intelligence API (development prototype)",
                  version="0.1.0", description=DESCRIPTION, lifespan=lifespan)
    install_error_handlers(app)
    # Last added = outermost: the access boundary rejects before any body byte is counted/read.
    app.add_middleware(BodySizeLimitMiddleware, limit_for=request_limit_for)
    app.add_middleware(LocalDevelopmentBoundaryMiddleware)
    app.include_router(health.router)
    app.include_router(analysis.router)
    app.include_router(users.router)
    app.include_router(careers.router)
    logger.warning("Career Intelligence API is a development prototype without authentication.")
    return app


app = create_app()
