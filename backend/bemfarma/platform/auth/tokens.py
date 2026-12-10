"""Sign and verify JWTs (HS256) with explicit, typed claims."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from bemfarma.platform.auth.constants import (
    ALGORITHM,
    CLAIM_EXPIRES_AT,
    CLAIM_FAMILY_ID,
    CLAIM_ISSUED_AT,
    CLAIM_ISSUER,
    CLAIM_JTI,
    CLAIM_KIND,
    CLAIM_SUBJECT,
    ISSUER,
    LEEWAY_SECONDS,
    REQUIRED_CLAIMS,
)
from bemfarma.platform.auth.exceptions import ExpiredTokenError, InvalidTokenError


@dataclass(frozen=True, slots=True)
class TokenClaims:
    subject: uuid.UUID
    token_id: uuid.UUID
    token_type: str
    issued_at: datetime
    expires_at: datetime
    family_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class TokenSettings:
    """Signing key and lifetimes, built once from the application settings."""

    signing_key: str
    access_ttl: timedelta
    refresh_ttl: timedelta


@dataclass(frozen=True, slots=True)
class IssuedToken:
    token: str
    claims: TokenClaims


def issue_token(
    *,
    signing_key: str,
    subject: uuid.UUID,
    token_type: str,
    ttl: timedelta,
    token_id: uuid.UUID | None = None,
    family_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> IssuedToken:
    issued_at = (now or datetime.now(UTC)).replace(microsecond=0)
    claims = TokenClaims(
        subject=subject,
        token_id=token_id or uuid.uuid4(),
        token_type=token_type,
        issued_at=issued_at,
        expires_at=issued_at + ttl,
        family_id=family_id,
    )
    payload: dict[str, str | int] = {
        CLAIM_SUBJECT: str(claims.subject),
        CLAIM_JTI: str(claims.token_id),
        CLAIM_KIND: token_type,
        CLAIM_ISSUED_AT: int(issued_at.timestamp()),
        CLAIM_EXPIRES_AT: int(claims.expires_at.timestamp()),
        CLAIM_ISSUER: ISSUER,
    }
    if family_id is not None:
        payload[CLAIM_FAMILY_ID] = str(family_id)
    return IssuedToken(jwt.encode(payload, signing_key, algorithm=ALGORITHM), claims)


def decode_token(token: str, *, expected_type: str, signing_key: str) -> TokenClaims:
    """Verify signature, expiry, issuer, and type; return the claims."""
    try:
        payload: dict[str, object] = jwt.decode(
            token,
            signing_key,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            leeway=LEEWAY_SECONDS,
            options={'require': REQUIRED_CLAIMS},
        )
    except jwt.ExpiredSignatureError as error:
        raise ExpiredTokenError('Token expired.') from error
    except jwt.PyJWTError as error:
        raise InvalidTokenError(f'Token rejected: {type(error).__name__}.') from error
    if payload.get(CLAIM_KIND) != expected_type:
        raise InvalidTokenError(f'Expected a {expected_type} token.')
    family = payload.get(CLAIM_FAMILY_ID)
    return TokenClaims(
        subject=_uuid_claim(payload, CLAIM_SUBJECT),
        token_id=_uuid_claim(payload, CLAIM_JTI),
        token_type=expected_type,
        issued_at=_time_claim(payload, CLAIM_ISSUED_AT),
        expires_at=_time_claim(payload, CLAIM_EXPIRES_AT),
        family_id=_uuid_claim(payload, CLAIM_FAMILY_ID) if family is not None else None,
    )


def _uuid_claim(payload: dict[str, object], name: str) -> uuid.UUID:
    value = payload.get(name)
    if not isinstance(value, str):
        raise InvalidTokenError(f'Claim {name!r} must be a string.')
    try:
        return uuid.UUID(value)
    except ValueError as error:
        raise InvalidTokenError(f'Claim {name!r} must be a UUID.') from error


def _time_claim(payload: dict[str, object], name: str) -> datetime:
    value = payload.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidTokenError(f'Claim {name!r} must be a timestamp.')
    return datetime.fromtimestamp(value, UTC)
