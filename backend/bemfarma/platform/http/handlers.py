"""FastAPI exception handlers that turn every error into a coded error envelope.

Domain errors are translated by each context's routes, which raise `HttpError` with the status.
"""

import logging
from collections.abc import Sequence

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from bemfarma.platform.http import codes
from bemfarma.platform.http.constants import (
    DEFAULT_VALIDATION_CODE,
    HTTP_STATUS_CODES,
    NON_FIELD_ERRORS,
    REQUEST_LOCATIONS,
    VALIDATION_CODES_BY_ERROR_TYPE,
)
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.responses import error_response

logger = logging.getLogger(__name__)


def field_name(location: Sequence[int | str]) -> str:
    """`('body', 'address', 'state')` → `address.state`; the request part is dropped."""
    parts = list(location)
    if parts and parts[0] in REQUEST_LOCATIONS:
        parts = parts[1:]
    return '.'.join(str(part) for part in parts) or NON_FIELD_ERRORS


def validation_field_codes(errors: Sequence[object]) -> dict[str, list[str]]:
    """Group Pydantic errors as `{"field": ["error.validation_<code>"]}`, keeping their order."""
    grouped: dict[str, list[str]] = {}
    for error in errors:
        if not isinstance(error, dict):
            continue
        location = error.get('loc', ())
        error_type = error.get('type', '')
        name = field_name(location if isinstance(location, tuple | list) else ())
        code = VALIDATION_CODES_BY_ERROR_TYPE.get(str(error_type), DEFAULT_VALIDATION_CODE)
        field_codes = grouped.setdefault(name, [])
        coded = f'{codes.VALIDATION_FIELD_PREFIX}{code}'
        if coded not in field_codes:
            field_codes.append(coded)
    return grouped


def handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, HttpError):
        return handle_unexpected_error(request, exc)
    return error_response(exc.detail_code, exc.status_code, headers=exc.headers)


def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        return handle_unexpected_error(request, exc)
    return error_response(
        codes.VALIDATION_FAILED, status.HTTP_400_BAD_REQUEST, fields=validation_field_codes(exc.errors())
    )


def handle_framework_http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):
        return handle_unexpected_error(request, exc)
    code = HTTP_STATUS_CODES.get(exc.status_code, codes.REQUEST_FAILED)
    return error_response(code, exc.status_code, headers=exc.headers)


def handle_not_implemented(request: Request, exc: Exception) -> JSONResponse:
    """Skeleton endpoints whose service is not implemented yet answer 501, not a generic 500."""
    if not isinstance(exc, NotImplementedError):
        return handle_unexpected_error(request, exc)
    logger.warning(
        'http.endpoint_not_implemented', extra={'method': request.method, 'path': request.url.path}
    )
    return error_response(codes.NOT_IMPLEMENTED, status.HTTP_501_NOT_IMPLEMENTED)


def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        'http.unhandled_exception',
        extra={'method': request.method, 'path': request.url.path, 'exception_type': type(exc).__name__},
    )
    return error_response(codes.INTERNAL, status.HTTP_500_INTERNAL_SERVER_ERROR)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HttpError, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_framework_http_error)
    app.add_exception_handler(NotImplementedError, handle_not_implemented)
    app.add_exception_handler(Exception, handle_unexpected_error)
