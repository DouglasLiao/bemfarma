import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from django.conf import settings

from bemfarma.platform.auth.constants import ACCESS_KIND, ALGORITHM, REFRESH_KIND
from bemfarma.platform.auth.exceptions import ExpiredTokenError, InvalidTokenError
from bemfarma.platform.auth.tokens import decode_token, issue_token

TTL = timedelta(minutes=5)


def test_issued_tokens_round_trip_with_typed_claims() -> None:
    subject, family = uuid.uuid4(), uuid.uuid4()
    issued = issue_token(subject=subject, token_type=REFRESH_KIND, ttl=TTL, family_id=family)

    claims = decode_token(issued.token, expected_type=REFRESH_KIND)

    assert claims == issued.claims
    assert (claims.subject, claims.family_id) == (subject, family)


def test_expired_tokens_are_reported_as_expired() -> None:
    issued = issue_token(
        subject=uuid.uuid4(), token_type=ACCESS_KIND, ttl=TTL, now=datetime.now(UTC) - timedelta(hours=1)
    )

    with pytest.raises(ExpiredTokenError):
        decode_token(issued.token, expected_type=ACCESS_KIND)


def test_tokens_of_another_type_are_rejected() -> None:
    refresh = issue_token(subject=uuid.uuid4(), token_type=REFRESH_KIND, ttl=TTL)

    with pytest.raises(InvalidTokenError):
        decode_token(refresh.token, expected_type=ACCESS_KIND)


@pytest.mark.parametrize(
    'token',
    [
        'not-a-jwt',
        jwt.encode({'sub': 'x'}, settings.JWT_SIGNING_KEY, algorithm=ALGORITHM),
        jwt.encode({'typ': 'access'}, 'another-signing-key-with-at-least-32-characters', algorithm=ALGORITHM),
        jwt.encode({'typ': 'access'}, key='', algorithm='none'),
    ],
)
def test_forged_or_incomplete_tokens_are_rejected(token: str) -> None:
    with pytest.raises(InvalidTokenError):
        decode_token(token, expected_type=ACCESS_KIND)
