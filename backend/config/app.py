"""FastAPI application (ADR 0015). Served as `uvicorn --factory config.app:create_app`.

The Django project keeps serving the endpoints that are not ported yet; each context's router is
mounted here as it moves.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from bemfarma.platform.database import (
    configure_session_factory,
    create_database_engine,
    create_session_factory,
)
from bemfarma.platform.health.routes import router as health_router
from bemfarma.platform.http.handlers import register_exception_handlers
from bemfarma.platform.http.middleware import log_requests
from bemfarma.platform.logging import configure_logging
from config.constants import API_PREFIX, API_TITLE, DOCS_URL, FRAMEWORK_LOGGERS, OPENAPI_URL
from config.environment import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    configure_logging(resolved.log_level, FRAMEWORK_LOGGERS)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_database_engine(resolved.database_url)
        app.state.settings = resolved
        session_factory = create_session_factory(engine)
        app.state.session_factory = session_factory
        configure_session_factory(session_factory)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title=API_TITLE,
        lifespan=lifespan,
        openapi_url=OPENAPI_URL if resolved.debug else None,
        docs_url=DOCS_URL if resolved.debug else None,
        redoc_url=None,
    )
    register_exception_handlers(app)
    app.middleware('http')(log_requests)
    app.include_router(health_router, prefix=API_PREFIX)
    return app
