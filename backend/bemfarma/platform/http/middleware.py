"""Request middleware: correlation ID and one structured log line per request."""

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.routing import BaseRoute, Route

from bemfarma.platform.http.constants import MAX_REQUEST_ID_LENGTH, REQUEST_ID_HEADER

logger = logging.getLogger(__name__)

CallNext = Callable[[Request], Awaitable[Response]]


def request_id_for(request: Request) -> str:
    """Reuse a sane incoming `X-Request-ID` so logs correlate across services, else generate one."""
    incoming = request.headers.get(REQUEST_ID_HEADER, '').strip()
    if incoming and len(incoming) <= MAX_REQUEST_ID_LENGTH and incoming.isprintable():
        return incoming
    return str(uuid.uuid4())


def route_template(request: Request) -> str:
    """The matched route's path template (`/api/v1/catalog/products/{product_id}/`), never raw IDs."""
    route = request.scope.get('route')
    if isinstance(route, Route):
        return route.path
    if isinstance(route, BaseRoute):
        return type(route).__name__
    return 'unmatched'


async def log_requests(request: Request, call_next: CallNext) -> Response:
    request_id = request_id_for(request)
    request.state.request_id = request_id
    started = time.perf_counter()
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    logger.info(
        'http.request_completed',
        extra={
            'request_id': request_id,
            'method': request.method,
            'route': route_template(request),
            'status_code': response.status_code,
            'duration_ms': round((time.perf_counter() - started) * 1000, 2),
        },
    )
    return response
