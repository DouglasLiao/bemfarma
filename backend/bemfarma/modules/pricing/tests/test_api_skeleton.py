"""Phase 2 skeleton: pricing endpoints exist, enforce access, and answer 501 until implemented."""

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import create_staff_user, register_customer
from bemfarma.modules.pricing.tests.constants import (
    ADDRESS_ID,
    COUPON_CODE,
    COUPONS_URL,
    CUSTOMER_CPF,
    CUSTOMER_EMAIL,
    DISCOUNT_BASIS_POINTS,
    EFFECTIVE_FROM,
    LOGIN_URL,
    POLICIES_URL,
    POLICY_SOURCE,
    PRICE_CENTS,
    PRICES_URL,
    PRODUCT_ID,
    PROMOTIONS_URL,
    PUBLIC_PRICE_URL,
    QUOTES_URL,
    STAFF_EMAIL,
    TEST_NAME,
    TEST_PASSWORD,
)
from bemfarma.platform.http import codes

STAFF_REQUESTS = (
    (
        PRICES_URL,
        {
            'product_id': str(PRODUCT_ID),
            'tier': 'BASE',
            'price_cents': PRICE_CENTS,
            'effective_from': EFFECTIVE_FROM,
        },
    ),
    (
        PROMOTIONS_URL,
        {
            'name': 'Synthetic promotion',
            'product_id': str(PRODUCT_ID),
            'discount_kind': 'PERCENT',
            'discount_value': DISCOUNT_BASIS_POINTS,
            'effective_from': EFFECTIVE_FROM,
        },
    ),
    (
        COUPONS_URL,
        {
            'code': COUPON_CODE,
            'discount_kind': 'PERCENT',
            'discount_value': DISCOUNT_BASIS_POINTS,
            'effective_from': EFFECTIVE_FROM,
        },
    ),
    (
        POLICIES_URL,
        {'product_id': str(PRODUCT_ID), 'source': POLICY_SOURCE, 'effective_from': EFFECTIVE_FROM},
    ),
)
QUOTE_BODY = {'address_id': str(ADDRESS_ID), 'lines': [{'product_id': str(PRODUCT_ID), 'quantity': 1}]}


def bearer(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(LOGIN_URL, json={'email': email, 'password': TEST_PASSWORD})
    assert response.status_code == status.HTTP_200_OK, response.json()
    return {'Authorization': f'Bearer {response.json()["data"]["access_token"]}'}


@pytest.fixture
def staff_headers(api_client: TestClient, session: Session) -> dict[str, str]:
    create_staff_user(session, email=STAFF_EMAIL, password=TEST_PASSWORD, full_name=TEST_NAME)
    return bearer(api_client, STAFF_EMAIL)


@pytest.fixture
def customer_headers(api_client: TestClient, session: Session) -> dict[str, str]:
    register_customer(
        session, email=CUSTOMER_EMAIL, password=TEST_PASSWORD, full_name=TEST_NAME, cpf=CUSTOMER_CPF
    )
    return bearer(api_client, CUSTOMER_EMAIL)


def staff_statuses(client: TestClient, headers: dict[str, str]) -> list[int]:
    return [client.post(url, json=body, headers=headers).status_code for url, body in STAFF_REQUESTS]


def test_public_price_is_open_and_not_implemented(api_client: TestClient) -> None:
    response = api_client.get(PUBLIC_PRICE_URL.format(product_id=PRODUCT_ID))

    assert response.status_code == status.HTTP_501_NOT_IMPLEMENTED
    assert response.json() == {'detail': codes.NOT_IMPLEMENTED}


def test_quotes_need_a_customer(api_client: TestClient) -> None:
    assert api_client.post(QUOTES_URL, json=QUOTE_BODY).status_code == status.HTTP_401_UNAUTHORIZED


def test_quotes_resolve_the_state_from_a_stored_address(
    api_client: TestClient, customer_headers: dict[str, str]
) -> None:
    response = api_client.post(QUOTES_URL, json=QUOTE_BODY, headers=customer_headers)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {'detail': 'error.accounts_address_not_found'}


def test_quotes_never_accept_a_client_chosen_state(
    api_client: TestClient, customer_headers: dict[str, str]
) -> None:
    response = api_client.post(QUOTES_URL, json={**QUOTE_BODY, 'state': 'SP'}, headers=customer_headers)

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_staff_endpoints_refuse_anonymous_and_customers(
    api_client: TestClient, customer_headers: dict[str, str]
) -> None:
    assert staff_statuses(api_client, {}) == [status.HTTP_401_UNAUTHORIZED] * len(STAFF_REQUESTS)
    assert staff_statuses(api_client, customer_headers) == [status.HTTP_403_FORBIDDEN] * len(STAFF_REQUESTS)


def test_staff_reach_the_not_implemented_services(
    api_client: TestClient, staff_headers: dict[str, str]
) -> None:
    assert staff_statuses(api_client, staff_headers) == [status.HTTP_501_NOT_IMPLEMENTED] * len(
        STAFF_REQUESTS
    )
