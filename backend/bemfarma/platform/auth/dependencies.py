"""FastAPI dependencies for `Authorization: Bearer <access token>`.

Access tokens are stateless; revocation happens on refresh, so keep access TTLs short.
`AccessClaims` only verifies the token, so its subject may belong to a disabled account. Routes use
`AuthenticatedSubject` (active user) or `StaffSubject` (active staff member) instead, which also ask
the `SubjectDirectory` that the composition root (`config.app`) wires into `app.state` (ADR 0015).
"""

import logging
import uuid
from typing import Annotated, Protocol, runtime_checkable

from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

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
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)

CHALLENGE = {'WWW-Authenticate': AUTH_SCHEME}


@runtime_checkable
class SubjectDirectory(Protocol):
    """Account lookups behind the subject dependencies, implemented by the accounts context."""

    def is_active_user(self, session: Session, *, user_id: uuid.UUID) -> bool: ...

    def is_active_staff(self, session: Session, *, user_id: uuid.UUID) -> bool: ...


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


def get_subject_directory(request: Request) -> SubjectDirectory:
    subject_directory = request.app.state.subject_directory
    if not isinstance(subject_directory, SubjectDirectory):
        raise RuntimeError('The application has no subject directory; build it with config.app.create_app().')
    return subject_directory


Subjects = Annotated[SubjectDirectory, Depends(get_subject_directory)]
RequestSession = Annotated[Session, Depends(get_session)]


def authenticated_subject(claims: AccessClaims, subjects: Subjects, session: RequestSession) -> uuid.UUID:
    """Subject of a valid access token whose account is still active, else the token's 401."""
    if not subjects.is_active_user(session, user_id=claims.subject):
        logger.info('auth.access_token_subject_inactive', extra={'user_id': str(claims.subject)})
        raise rejected_token()
    return claims.subject


def staff_subject(claims: AccessClaims, subjects: Subjects, session: RequestSession) -> uuid.UUID:
    """Subject of a valid access token that belongs to an active staff member, else 403."""
    if not subjects.is_active_staff(session, user_id=claims.subject):
        logger.info('auth.staff_access_denied', extra={'user_id': str(claims.subject)})
        raise HttpError(status.HTTP_403_FORBIDDEN, codes.FORBIDDEN)
    return claims.subject


AuthenticatedSubject = Annotated[uuid.UUID, Depends(authenticated_subject)]
StaffSubject = Annotated[uuid.UUID, Depends(staff_subject)]
