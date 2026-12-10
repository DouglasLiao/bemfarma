"""DRF exception handler that turns framework errors into coded error envelopes.

Domain errors are translated by each context's views, which choose the HTTP status.
"""

import logging
from collections.abc import Mapping

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from bemfarma.platform.http import codes
from bemfarma.platform.http.drf.exceptions import CodedAuthenticationFailed
from bemfarma.platform.http.drf.responses import error_response
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)

FRAMEWORK_ERROR_CODES: tuple[tuple[type[Exception], str], ...] = (
    (Http404, codes.NOT_FOUND),
    (DjangoPermissionDenied, codes.FORBIDDEN),
    (exceptions.NotAuthenticated, codes.NOT_AUTHENTICATED),
    (exceptions.AuthenticationFailed, codes.AUTHENTICATION_FAILED),
    (exceptions.PermissionDenied, codes.FORBIDDEN),
    (exceptions.NotFound, codes.NOT_FOUND),
    (exceptions.MethodNotAllowed, codes.METHOD_NOT_ALLOWED),
    (exceptions.UnsupportedMediaType, codes.UNSUPPORTED_MEDIA_TYPE),
    (exceptions.Throttled, codes.THROTTLED),
)


def field_codes(raw_codes: object, prefix: str = '') -> dict[str, list[str]]:
    """Flatten DRF validation codes into `{"field": ["error.validation_<code>"]}`."""
    if isinstance(raw_codes, Mapping):
        flattened: dict[str, list[str]] = {}
        for name, nested in raw_codes.items():
            flattened.update(field_codes(nested, f'{prefix}{name}' if not prefix else f'{prefix}.{name}'))
        return flattened
    if isinstance(raw_codes, list | tuple):
        leaf_codes = [f'{codes.VALIDATION_FIELD_PREFIX}{code}' for code in raw_codes if isinstance(code, str)]
        flattened = {prefix or 'non_field_errors': leaf_codes} if leaf_codes else {}
        for index, nested in enumerate(raw_codes):
            if not isinstance(nested, str):
                flattened.update(field_codes(nested, f'{prefix}.{index}' if prefix else str(index)))
        return flattened
    if isinstance(raw_codes, str):
        return {prefix or 'non_field_errors': [f'{codes.VALIDATION_FIELD_PREFIX}{raw_codes}']}
    return {}


def coded_exception_handler(exc: Exception, context: dict[str, object]) -> Response:
    if isinstance(exc, HttpError):
        return error_response(exc.detail_code, exc.status_code)
    framework_response = exception_handler(exc, context)
    if framework_response is None:
        logger.exception('http.unhandled_exception', extra={'view': type(context.get('view')).__name__})
        return error_response(codes.INTERNAL, status.HTTP_500_INTERNAL_SERVER_ERROR)

    if isinstance(exc, CodedAuthenticationFailed):
        coded = error_response(exc.detail_code, framework_response.status_code)
    elif isinstance(exc, exceptions.ValidationError):
        coded = error_response(
            codes.VALIDATION_FAILED, status.HTTP_400_BAD_REQUEST, fields=field_codes(exc.get_codes())
        )
    else:
        code = next(
            (code for exception_type, code in FRAMEWORK_ERROR_CODES if isinstance(exc, exception_type)),
            codes.REQUEST_FAILED,
        )
        coded = error_response(code, framework_response.status_code)
    for header, value in framework_response.items():
        coded[header] = value
    return coded
