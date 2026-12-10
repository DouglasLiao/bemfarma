from datetime import UTC, datetime, timedelta
from http import HTTPStatus

import pytest
from django.test import Client
from rest_framework.throttling import ScopedRateThrottle

from bemfarma.modules.accounts.api.codes import AUTH_THROTTLE_SCOPE
from bemfarma.modules.accounts.models import RefreshToken
from bemfarma.modules.accounts.tests.constants import (
    ADDRESSES_URL,
    CUSTOMER_EMAIL,
    CUSTOMER_NAME,
    LOGIN_URL,
    LOGOUT_URL,
    OTHER_VALID_CPF,
    PROFILE_URL,
    REFRESH_URL,
    REGISTER_URL,
    STRONG_PASSWORD,
    VALID_CPF,
    WEAK_PASSWORD,
    WRONG_PASSWORD,
)
from bemfarma.platform.auth.constants import ACCESS_KIND
from bemfarma.platform.auth.tokens import issue_token

pytestmark = pytest.mark.django_db


def register(
    client: Client, email: str = CUSTOMER_EMAIL, cpf: str = VALID_CPF, password: str = STRONG_PASSWORD
) -> tuple[int, dict[str, object]]:
    response = client.post(
        REGISTER_URL,
        {'email': email, 'password': password, 'full_name': CUSTOMER_NAME, 'cpf': cpf},
        content_type='application/json',
    )
    body: dict[str, object] = response.json()
    return response.status_code, body


def login(client: Client, password: str = STRONG_PASSWORD) -> dict[str, str]:
    response = client.post(
        LOGIN_URL, {'email': CUSTOMER_EMAIL, 'password': password}, content_type='application/json'
    )
    assert response.status_code == HTTPStatus.OK, response.json()
    data: dict[str, str] = response.json()['data']
    return data


def post_refresh(client: Client, url: str, refresh_token: str) -> tuple[int, str]:
    response = client.post(url, {'refresh_token': refresh_token}, content_type='application/json')
    return response.status_code, response.json()['detail']


def bearer(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def test_register_login_and_read_the_profile(client: Client) -> None:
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
        ({'cpf': OTHER_VALID_CPF}, HTTPStatus.CONFLICT, 'error.accounts_email_already_registered'),
        ({'email': 'other@example.test'}, HTTPStatus.CONFLICT, 'error.accounts_cpf_already_registered'),
    ],
)
def test_registration_errors_are_coded(
    client: Client, overrides: dict[str, str], expected_status: int, expected_code: str
) -> None:
    register(client)

    assert register(client, **overrides) == (expected_status, {'detail': expected_code})


def test_wrong_password_and_unknown_email_look_the_same(client: Client) -> None:
    register(client)

    wrong = client.post(
        LOGIN_URL, {'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD}, content_type='application/json'
    )
    unknown = client.post(
        LOGIN_URL,
        {'email': 'nobody@example.test', 'password': STRONG_PASSWORD},
        content_type='application/json',
    )

    assert wrong.status_code == unknown.status_code == HTTPStatus.UNAUTHORIZED
    assert wrong.json() == unknown.json() == {'detail': 'error.accounts_invalid_credentials'}


def test_protected_endpoints_require_a_valid_access_token(client: Client) -> None:
    register(client)
    tokens = login(client)
    expired = issue_token(
        subject=RefreshToken.objects.get().user_id,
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
    assert anonymous['WWW-Authenticate'] == 'Bearer'
    assert with_refresh.json()['detail'] == 'error.auth_token_invalid'
    assert (with_expired.status_code, with_expired.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.auth_token_expired',
    )


def test_refresh_rotates_and_reuse_revokes_the_whole_session(client: Client) -> None:
    register(client)
    first = login(client)

    status, code = post_refresh(client, REFRESH_URL, first['refresh_token'])
    assert (status, code) == (HTTPStatus.OK, 'success.accounts_session_refreshed')
    second_refresh = client.post(
        REFRESH_URL, {'refresh_token': first['refresh_token']}, content_type='application/json'
    )

    assert (second_refresh.status_code, second_refresh.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.accounts_refresh_token_reused',
    )
    assert not RefreshToken.objects.filter(revoked_at__isnull=True).exists()


def test_logout_revokes_the_session_only(client: Client) -> None:
    register(client)
    session = login(client)
    other_session = login(client)

    assert post_refresh(client, LOGOUT_URL, session['refresh_token']) == (
        HTTPStatus.OK,
        'success.accounts_logged_out',
    )
    assert post_refresh(client, REFRESH_URL, session['refresh_token']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.accounts_refresh_token_reused',
    )
    assert post_refresh(client, REFRESH_URL, other_session['refresh_token'])[0] == HTTPStatus.OK
    assert post_refresh(client, LOGOUT_URL, 'garbage') == (
        HTTPStatus.UNAUTHORIZED,
        'error.accounts_refresh_token_invalid',
    )


def test_customers_manage_their_own_addresses(client: Client) -> None:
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

    created = client.post(
        ADDRESSES_URL, address, content_type='application/json', headers=bearer(tokens['access_token'])
    )
    listed = client.get(ADDRESSES_URL, headers=bearer(tokens['access_token']))
    invalid = client.post(
        ADDRESSES_URL,
        {**address, 'state': 'XX'},
        content_type='application/json',
        headers=bearer(tokens['access_token']),
    )

    assert (created.status_code, created.json()['detail']) == (
        HTTPStatus.CREATED,
        'success.accounts_address_added',
    )
    assert created.json()['data']['is_default'] is True
    assert [item['id'] for item in listed.json()['data']['results']] == [created.json()['data']['id']]
    assert invalid.json()['fields'] == {'state': ['error.validation_invalid_choice']}


def test_credential_endpoints_are_rate_limited(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ScopedRateThrottle, 'THROTTLE_RATES', {AUTH_THROTTLE_SCOPE: '2/minute'})
    for _ in range(2):
        client.post(
            LOGIN_URL, {'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD}, content_type='application/json'
        )

    throttled = client.post(
        LOGIN_URL, {'email': CUSTOMER_EMAIL, 'password': WRONG_PASSWORD}, content_type='application/json'
    )

    assert (throttled.status_code, throttled.json()['detail']) == (
        HTTPStatus.TOO_MANY_REQUESTS,
        'error.throttled',
    )
