"""Constants of the HTTP conventions shared by every context's API."""

from fastapi import status

from bemfarma.platform.http import codes

SUCCESS_PREFIX = 'success.'
ERROR_PREFIX = 'error.'
NON_FIELD_ERRORS = 'non_field_errors'

# Request parts that FastAPI puts first in a validation error location; field names follow them.
REQUEST_LOCATIONS = frozenset({'body', 'query', 'path', 'header', 'cookie'})

# Pydantic error types translated to the validation codes the frontend already knows
# (`error.validation_<code>`). Unlisted types become `invalid`.
DEFAULT_VALIDATION_CODE = 'invalid'
VALIDATION_CODES_BY_ERROR_TYPE: dict[str, str] = {
    'missing': 'required',
    'string_too_long': 'max_length',
    'string_too_short': 'min_length',
    'too_long': 'max_length',
    'too_short': 'min_length',
    'less_than_equal': 'max_value',
    'less_than': 'max_value',
    'greater_than_equal': 'min_value',
    'greater_than': 'min_value',
    'enum': 'invalid_choice',
    'literal_error': 'invalid_choice',
}

REQUEST_ID_HEADER = 'X-Request-ID'
MAX_REQUEST_ID_LENGTH = 128

# Starlette HTTP errors (unknown routes, wrong methods) that carry their own generic code.
HTTP_STATUS_CODES: dict[int, str] = {
    status.HTTP_401_UNAUTHORIZED: codes.NOT_AUTHENTICATED,
    status.HTTP_403_FORBIDDEN: codes.FORBIDDEN,
    status.HTTP_404_NOT_FOUND: codes.NOT_FOUND,
    status.HTTP_405_METHOD_NOT_ALLOWED: codes.METHOD_NOT_ALLOWED,
    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: codes.UNSUPPORTED_MEDIA_TYPE,
    status.HTTP_429_TOO_MANY_REQUESTS: codes.THROTTLED,
}

# Rate limiting (`bemfarma.platform.http.rate_limit`): `<count>/<period>`, period by first letter.
RATE_PERIOD_SECONDS: dict[str, int] = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}
RATE_LIMIT_KEY_PREFIX = 'rate-limit'
RETRY_AFTER_HEADER = 'Retry-After'
UNKNOWN_CLIENT = 'unknown'
