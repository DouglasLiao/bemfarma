"""Token verification failures, with stable codes for the HTTP boundary."""

from bemfarma.platform.auth.constants import AUTH_EXPIRED_CODE, AUTH_INVALID_CODE


class TokenError(Exception):
    code = AUTH_INVALID_CODE


class InvalidTokenError(TokenError):
    """Bad signature, malformed token, wrong type or issuer, or missing claims."""


class ExpiredTokenError(TokenError):
    code = AUTH_EXPIRED_CODE
