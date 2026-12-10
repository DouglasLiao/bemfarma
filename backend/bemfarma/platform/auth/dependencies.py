"""FastAPI dependencies for `Authorization: Bearer <access token>`.

Access tokens are stateless; revocation happens on refresh, so keep access TTLs short. These
dependencies only verify the token: routes that need an active account check it through the
accounts public service.
"""

import logging
from typing import Annotated

from fastapi import Depends, Request, status

from bemfarma.platform.auth.constants import (
    ACCESS_KIND,
    AUTH_INVALID_CODE,
    AUTH_SCHEME,
    AUTHORIZATION_HEADER,
    AUTHORIZATION_PARTS,
)
from bemfarma.platform.auth.exceptions import TokenError
from bemfarma.platform.auth.tokens import TokenClaims, TokenSettings, decode_token
from bemfarma.platform.http import codes
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)

CHALLENGE = {'WWW-Authenticate': AUTH_SCHEME}


def not_authenticated() -> HttpError:
    return HttpError(status.HTTP_401_UNAUTHORIZED, codes.NOT_AUTHENTICATED, headers=CHALLENGE)


def rejected_token(code: str = AUTH_INVALID_CODE) -> HttpError:
    return HttpError(status.HTTP_401_UNAUTHORIZED, code, headers=CHALLENGE)


def get_token_settings(request: Request) -> TokenSettings:
    token_settings = request.app.state.token_settings
    if not isinstance(token_settings, TokenSettings):
        raise RuntimeError('The application has no token settings; build it with config.app.create_app().')
    return token_settings


def access_claims(
    request: Request, token_settings: Annotated[TokenSettings, Depends(get_token_settings)]
) -> TokenClaims:
    """Claims of a valid access token, or a coded 401 with a `Bearer` challenge."""
    parts = request.headers.get(AUTHORIZATION_HEADER, '').split()
    if not parts or parts[0].lower() != AUTH_SCHEME.lower():
        raise not_authenticated()
    if len(parts) != AUTHORIZATION_PARTS:
        raise rejected_token()
    try:
        return decode_token(parts[1], expected_type=ACCESS_KIND, signing_key=token_settings.signing_key)
    except TokenError as error:
        logger.info('auth.access_token_rejected', extra={'reason': error.code})
        raise rejected_token(error.code) from error


AccessClaims = Annotated[TokenClaims, Depends(access_claims)]
