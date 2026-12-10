"""DRF authentication with `Authorization: Bearer <access token>`."""

import logging
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import NotAuthenticated
from rest_framework.request import Request

from bemfarma.platform.auth.constants import ACCESS_KIND, AUTH_INVALID_CODE, AUTH_SCHEME
from bemfarma.platform.auth.exceptions import TokenError
from bemfarma.platform.auth.tokens import TokenClaims, decode_token
from bemfarma.platform.http.drf.exceptions import CodedAuthenticationFailed

logger = logging.getLogger(__name__)


class JwtAuthentication(BaseAuthentication):
    """Stateless access tokens; revocation happens on refresh, so keep access TTLs short."""

    def authenticate(self, request: Request) -> tuple[AbstractBaseUser, TokenClaims] | None:
        parts = get_authorization_header(request).split()
        if not parts or parts[0].decode(errors='replace').lower() != AUTH_SCHEME.lower():
            return None
        if len(parts) != 2:  # noqa: PLR2004 - scheme and token
            raise CodedAuthenticationFailed(AUTH_INVALID_CODE)
        try:
            claims = decode_token(parts[1].decode(errors='replace'), expected_type=ACCESS_KIND)
        except TokenError as error:
            logger.info('auth.access_token_rejected', extra={'reason': error.code})
            raise CodedAuthenticationFailed(error.code) from error
        user = get_user_model().objects.filter(pk=claims.subject, is_active=True).first()
        if user is None:
            logger.info('auth.access_token_subject_inactive', extra={'user_id': str(claims.subject)})
            raise CodedAuthenticationFailed(AUTH_INVALID_CODE)
        return user, claims

    def authenticate_header(self, request: Request) -> str:
        return AUTH_SCHEME


def authenticated_subject(request: Request) -> uuid.UUID:
    """User ID of the access token that authenticated `request` (use behind IsAuthenticated)."""
    if not isinstance(request.auth, TokenClaims):
        raise NotAuthenticated
    return request.auth.subject
