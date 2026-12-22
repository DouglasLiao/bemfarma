import base64
import hashlib
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from http import HTTPStatus

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from bemfarma.modules.accounts import commands as accounts_commands
from bemfarma.modules.accounts.models import RefreshToken, User
from bemfarma.modules.accounts.services import EmailAlreadyRegisteredError, create_staff_user
from bemfarma.modules.accounts.tests.constants import (
    ADDRESSES_URL,
    CLIENT_ADDRESSES,
    CUSTOMER_EMAIL,
    CUSTOMER_NAME,
    LEGACY_ITERATIONS,
    LEGACY_SALT,
    LOGIN_URL,
    LOGOUT_URL,
    OTHER_EMAIL,
    OTHER_VALID_CPF,
    PROFILE_URL,
    REFRESH_URL,
    REGISTER_URL,
    SHA256_HEX_LENGTH,
    STAFF_EMAIL,
    STAFF_NAME,
    STRONG_PASSWORD,
    VALID_CPF,
    WEAK_PASSWORD,
    WRONG_PASSWORD,
)
from bemfarma.platform.auth.constants import ACCESS_KIND
from bemfarma.platform.auth.tokens import TokenSettings, issue_token
from bemfarma.platform.database import atomic
from bemfarma.platform.http.rate_limit import RateLimits
from tests.sqlalchemy_fixtures import ClientFactory


@pytest.fixture
def client(api_client: TestClient) -> TestClient:
    return api_client


def register(
    client: TestClient, email: str = CUSTOMER_EMAIL, cpf: str = VALID_CPF, password: str = STRONG_PASSWORD
) -> tuple[int, dict[str, object]]:
    response = client.post(
        REGISTER_URL,
        json={'email': email, 'password': password, 'full_name': CUSTOMER_NAME, 'cpf': cpf},
    )
    body: dict[str, object] = response.json()
    return response.status_code, body


def login(client: TestClient, password: str = STRONG_PASSWORD) -> dict[str, str]:
    response = client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': password})
    assert response.status_code == HTTPStatus.OK, response.json()
    data: dict[str, str] = response.json()['data']
    return data


def post_refresh(client: TestClient, url: str, refresh_token: str) -> tuple[int, str]:
    response = client.post(url, json={'refresh_token': refresh_token})
    return response.status_code, response.json()['detail']


@contextmanager
def captured_logs(caplog: pytest.LogCaptureFixture, logger_name: str) -> Iterator[None]:
    """Capture INFO records of `logger_name`, which does not propagate to the root logger."""
    logger = logging.getLogger(logger_name)
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, logger=logger_name):
            yield
    finally:
        logger.removeHandler(caplog.handler)


def bearer(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def test_register_login_and_read_the_profile(client: TestClient) -> None:
    status, body = register(client)
    assert (status, body['detail']) == (HTTPStatus.CREATED, 'success.accounts_customer_registered')
    assert isinstance(body['data'], dict)
    assert 'password' not in body['data']

    tokens = login(client)
    profile = client.get(PROFILE_URL, headers=bearer(tokens['access_token']))

    assert profile.status_code == HTTPStatus.OK
    assert profile.json()['detail'] == 'success.accounts_profile_retrieved'
    assert profile.json()['data']['email'] == CUSTOMER_EMAIL
    assert profile.json()['data']['masked_cpf'] == '***.982.247-**'


@pytest.mark.parametrize(
    ('overrides', 'expected_status', 'expected_code'),
    [
        ({'password': WEAK_PASSWORD}, HTTPStatus.BAD_REQUEST, 'error.accounts_weak_password'),
        ({'cpf': '529.982.247-24'}, HTTPStatus.BAD_REQUEST, 'error.accounts_invalid_cpf'),
        ({'cpf': OTHER_VALID_CPF}, HTTPStatus.CONFLICT, 'error.accounts_registration_conflict'),
        ({'email': 'other@example.com'}, HTTPStatus.CONFLICT, 'error.accounts_registration_conflict'),
    ],
)
def test_registration_errors_are_coded(
    client: TestClient, overrides: dict[str, str], expected_status: int, expected_code: str
) -> None:
    register(client)

    assert register(client, **overrides) == (expected_status, {'detail': expected_code})


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    register(client)

    wrong = client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD})
    unknown = client.post(
        LOGIN_URL,
        json={'email': 'nobody@example.com', 'password': STRONG_PASSWORD},
    )

    assert wrong.status_code == unknown.status_code == HTTPStatus.UNAUTHORIZED
    assert wrong.json() == unknown.json() == {'detail': 'error.accounts_invalid_credentials'}


def test_protected_endpoints_require_a_valid_access_token(
    client: TestClient, session: Session, token_settings: TokenSettings
) -> None:
    register(client)
    tokens = login(client)
    with atomic(session):
        user_id = session.scalars(select(RefreshToken.user_id)).one()
    expired = issue_token(
        signing_key=token_settings.signing_key,
        subject=user_id,
        token_type=ACCESS_KIND,
        ttl=timedelta(minutes=1),
        now=datetime.now(UTC) - timedelta(hours=1),
    )

    anonymous = client.get(PROFILE_URL)
    with_refresh = client.get(PROFILE_URL, headers=bearer(tokens['refresh_token']))
    with_expired = client.get(PROFILE_URL, headers=bearer(expired.token))

    assert (anonymous.status_code, anonymous.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.not_authenticated',
    )
    assert anonymous.headers['WWW-Authenticate'] == 'Bearer'
    assert with_refresh.json()['detail'] == 'error.auth_token_invalid'
    assert (with_expired.status_code, with_expired.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.auth_token_expired',
    )


def test_refresh_rotates_and_reuse_revokes_the_whole_session(client: TestClient, session: Session) -> None:
    register(client)
    first = login(client)

    status, code = post_refresh(client, REFRESH_URL, first['refresh_token'])
    assert (status, code) == (HTTPStatus.OK, 'success.accounts_session_refreshed')
    second_refresh = client.post(REFRESH_URL, json={'refresh_token': first['refresh_token']})

    assert (second_refresh.status_code, second_refresh.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.accounts_refresh_token_reused',
    )
    with atomic(session):
        active = session.scalars(select(RefreshToken).where(RefreshToken.revoked_at.is_(None))).all()
    assert active == []


def test_logout_revokes_the_session_only(client: TestClient) -> None:
    register(client)
    session = login(client)
    other_session = login(client)

    assert post_refresh(client, LOGOUT_URL, session['refresh_token']) == (
        HTTPStatus.OK,
        'success.accounts_logged_out',
    )
    assert post_refresh(client, REFRESH_URL, session['refresh_token']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.accounts_refresh_token_invalid',
    )
    assert post_refresh(client, REFRESH_URL, other_session['refresh_token'])[0] == HTTPStatus.OK
    assert post_refresh(client, LOGOUT_URL, 'garbage') == (
        HTTPStatus.UNAUTHORIZED,
        'error.accounts_refresh_token_invalid',
    )


def test_customers_manage_their_own_addresses(client: TestClient) -> None:
    register(client)
    tokens = login(client)
    address = {
        'recipient_name': CUSTOMER_NAME,
        'postal_code': '01310-100',
        'street': 'Avenida Sintética',
        'number': '1000',
        'district': 'Centro',
        'city': 'São Paulo',
        'state': 'SP',
    }

    created = client.post(ADDRESSES_URL, json=address, headers=bearer(tokens['access_token']))
    listed = client.get(ADDRESSES_URL, headers=bearer(tokens['access_token']))
    invalid = client.post(
        ADDRESSES_URL,
        json={**address, 'state': 'XX'},
        headers=bearer(tokens['access_token']),
    )

    assert (created.status_code, created.json()['detail']) == (
        HTTPStatus.CREATED,
        'success.accounts_address_added',
    )
    assert created.json()['data']['is_default'] is True
    assert [item['id'] for item in listed.json()['data']['results']] == [created.json()['data']['id']]
    assert invalid.json()['fields'] == {'state': ['error.validation_invalid_choice']}


def test_refresh_after_logout_is_not_reported_as_theft(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    register(client)
    first = login(client)
    status, _ = post_refresh(client, REFRESH_URL, first['refresh_token'])
    assert status == HTTPStatus.OK
    assert post_refresh(client, LOGOUT_URL, first['refresh_token'])[0] == HTTPStatus.OK

    with captured_logs(caplog, accounts_commands.__name__):
        rotated = post_refresh(client, REFRESH_URL, first['refresh_token'])

    assert rotated == (HTTPStatus.UNAUTHORIZED, 'error.accounts_refresh_token_invalid')
    assert 'accounts.refresh_token_reuse_detected' not in caplog.messages


def test_credential_endpoints_are_rate_limited(api_client_factory: ClientFactory) -> None:
    client = api_client_factory(accounts_auth_throttle_rate='2/minute')
    for _ in range(2):
        client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD})

    throttled = client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD})

    assert (throttled.status_code, throttled.json()['detail']) == (
        HTTPStatus.TOO_MANY_REQUESTS,
        'error.throttled',
    )


def test_login_is_rate_limited_per_account_across_client_addresses(
    api_client_factory: ClientFactory,
) -> None:
    app = api_client_factory(accounts_auth_throttle_rate='2/minute').app
    assert isinstance(app, FastAPI)
    first, second, third = (TestClient(app, client=(address, 50000)) for address in CLIENT_ADDRESSES)
    attempt = {'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD}

    answers = [client.post(LOGIN_URL, json=attempt).status_code for client in (first, second)]
    throttled = third.post(LOGIN_URL, json={**attempt, 'email': CUSTOMER_EMAIL.upper()})
    other_account = third.post(LOGIN_URL, json={**attempt, 'email': OTHER_EMAIL})

    assert answers == [HTTPStatus.UNAUTHORIZED, HTTPStatus.UNAUTHORIZED]
    assert (throttled.status_code, throttled.json()['detail']) == (
        HTTPStatus.TOO_MANY_REQUESTS,
        'error.throttled',
    )
    assert 'Retry-After' in throttled.headers
    assert other_account.status_code == HTTPStatus.UNAUTHORIZED
    rate_limits = app.state.rate_limits
    assert isinstance(rate_limits, RateLimits)
    keys = [key.decode() for key in rate_limits.redis.scan_iter(match='rate-limit:*')]
    assert keys
    assert not [key for key in keys if CUSTOMER_EMAIL in key or OTHER_EMAIL in key]


def test_failed_logins_log_a_keyed_digest_not_the_email(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with captured_logs(caplog, accounts_commands.__name__):
        client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD})
        client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL.upper(), 'password': WRONG_PASSWORD})

    failures = [record for record in caplog.records if record.getMessage() == 'accounts.login_failed']
    digests = {getattr(record, 'identifier_digest', None) for record in failures}
    assert failures
    assert len(digests) == 1
    digest = digests.pop()
    assert isinstance(digest, str)
    assert len(digest) == SHA256_HEX_LENGTH
    assert all(CUSTOMER_EMAIL not in str(record.__dict__) for record in caplog.records)


def legacy_django_hash(password: str) -> str:
    derived = hashlib.pbkdf2_hmac('sha256', password.encode(), LEGACY_SALT.encode(), LEGACY_ITERATIONS)
    return f'pbkdf2_sha256${LEGACY_ITERATIONS}${LEGACY_SALT}${base64.b64encode(derived).decode()}'


def stored_hash(session: Session) -> str:
    with atomic(session):
        return session.scalars(select(User.password).where(User.email == CUSTOMER_EMAIL)).one()


def test_accounts_hashed_by_django_log_in_and_move_to_argon2(client: TestClient, session: Session) -> None:
    register(client)
    with atomic(session):
        session.execute(
            update(User)
            .where(User.email == CUSTOMER_EMAIL)
            .values(password=legacy_django_hash(STRONG_PASSWORD))
        )

    rejected = client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD})
    assert rejected.status_code == HTTPStatus.UNAUTHORIZED
    assert stored_hash(session).startswith('pbkdf2_sha256$')

    login(client)
    assert stored_hash(session).startswith('$argon2')
    login(client)


def test_deactivated_accounts_lose_access_with_valid_tokens(client: TestClient, session: Session) -> None:
    register(client)
    tokens = login(client)
    with atomic(session):
        session.execute(update(User).where(User.email == CUSTOMER_EMAIL).values(is_active=False))

    profile = client.get(PROFILE_URL, headers=bearer(tokens['access_token']))
    relogin = client.post(LOGIN_URL, json={'email': CUSTOMER_EMAIL, 'password': STRONG_PASSWORD})

    assert (profile.status_code, profile.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.auth_token_invalid',
    )
    assert relogin.json() == {'detail': 'error.accounts_invalid_credentials'}


def test_staff_accounts_have_no_cpf_and_log_in(client: TestClient, session: Session) -> None:
    staff = create_staff_user(session, email=STAFF_EMAIL, password=STRONG_PASSWORD, full_name=STAFF_NAME)

    response = client.post(LOGIN_URL, json={'email': STAFF_EMAIL, 'password': STRONG_PASSWORD})

    assert staff.masked_cpf is None
    assert response.status_code == HTTPStatus.OK
    with pytest.raises(EmailAlreadyRegisteredError):
        create_staff_user(session, email=STAFF_EMAIL, password=STRONG_PASSWORD, full_name=STAFF_NAME)
