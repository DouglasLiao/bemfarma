"""FastAPI application (ADR 0015). Served as `uvicorn --factory config.app:create_app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from redis import Redis

from bemfarma.architecture.api.routes import router as docs_diagram_router
from bemfarma.modules.accounts import services as accounts_services
from bemfarma.modules.accounts.api import codes as accounts_codes
from bemfarma.modules.accounts.api.routes import router as accounts_router
from bemfarma.modules.catalog.api.routes import router as catalog_router
from bemfarma.modules.compliance.api.routes import router as compliance_router
from bemfarma.modules.fulfillment.api.routes import router as fulfillment_router
from bemfarma.modules.inventory.api.routes import router as inventory_router
from bemfarma.modules.notifications.api.routes import router as notifications_router
from bemfarma.modules.ordering.api.routes import router as ordering_router
from bemfarma.modules.payments.api.routes import router as payments_router
from bemfarma.modules.prescriptions.api.routes import router as prescriptions_router
from bemfarma.modules.pricing.api.routes import router as pricing_router
from bemfarma.platform.auth.dependencies import SubjectDirectory
from bemfarma.platform.database import (
    configure_session_factory,
    create_database_engine,
    create_session_factory,
)
from bemfarma.platform.health.routes import router as health_router
from bemfarma.platform.http.handlers import register_exception_handlers
from bemfarma.platform.http.middleware import log_requests
from bemfarma.platform.http.rate_limit import RateLimits
from bemfarma.platform.logging import configure_logging
from config.constants import (
    API_PREFIX,
    API_TITLE,
    DOCS_DIAGRAM_PREFIX,
    DOCS_URL,
    FRAMEWORK_LOGGERS,
    OPENAPI_URL,
)
from config.environment import Settings, get_settings

# One router per bounded context, in the order of `CONTEXT_PACKAGES`, mounted under API_PREFIX.
CONTEXT_ROUTERS: tuple[APIRouter, ...] = (
    accounts_router,
    catalog_router,
    inventory_router,
    pricing_router,
    ordering_router,
    prescriptions_router,
    payments_router,
    fulfillment_router,
    compliance_router,
    notifications_router,
)

# The accounts public service answers the platform's subject lookups (ADR 0015 §4).
SUBJECT_DIRECTORY: SubjectDirectory = accounts_services


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    configure_logging(resolved.log_level, FRAMEWORK_LOGGERS)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_database_engine(resolved.database_url)
        redis = Redis.from_url(resolved.redis_cache_url)
        session_factory = create_session_factory(engine)
        app.state.settings = resolved
        app.state.session_factory = session_factory
        app.state.token_settings = resolved.token_settings
        app.state.subject_directory = SUBJECT_DIRECTORY
        app.state.pharmacy_state = resolved.pharmacy_state.value
        app.state.rate_limits = RateLimits(
            redis=redis,
            rates={
                accounts_codes.AUTH_THROTTLE_SCOPE: resolved.accounts_auth_rate,
                accounts_codes.LOGIN_ACCOUNT_THROTTLE_SCOPE: resolved.accounts_auth_rate,
            },
        )
        configure_session_factory(session_factory)
        try:
            yield
        finally:
            redis.close()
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
    for router in CONTEXT_ROUTERS:
        app.include_router(router, prefix=API_PREFIX)
    # Architecture explorer data (ADR 0014); the page itself is served by the Next.js frontend.
    app.include_router(docs_diagram_router, prefix=DOCS_DIAGRAM_PREFIX)
    return app
