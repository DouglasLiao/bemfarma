"""Phase 2 skeleton: pricing endpoints exist, enforce access, and answer 501 until implemented."""

import uuid
from collections.abc import Sequence

import pytest
from fastapi import FastAPI, status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import create_staff_user, register_customer
from bemfarma.modules.pricing.api import routes as pricing_routes
from bemfarma.modules.pricing.dtos import PriceQuoteDTO, PublicPriceDTO, QuoteLineInput
from bemfarma.modules.pricing.exceptions import PmcRequiredError
from bemfarma.modules.pricing.tests.constants import (
    ADDRESS_ID,
    COUPON_CODE,
    COUPONS_URL,
    CUSTOMER_CPF,
    CUSTOMER_EMAIL,
    DISCOUNT_BASIS_POINTS,
    EFFECTIVE_BEFORE_START,
    EFFECTIVE_FROM,
    FIXED_DISCOUNT_CENTS,
    LOGIN_URL,
    OVERSIZED_INTEGER,
    PERCENT_OVER_LIMIT,
    PHARMACY_STATE,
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
    response = api_client.post(
        QUOTES_URL, json={**QUOTE_BODY, 'state': PHARMACY_STATE}, headers=customer_headers
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()['fields'] == {'state': ['error.validation_invalid']}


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


PROMOTION_BODY = STAFF_REQUESTS[1][1]
COUPON_BODY = STAFF_REQUESTS[2][1]


@pytest.mark.parametrize(('url', 'body'), [(PROMOTIONS_URL, PROMOTION_BODY), (COUPONS_URL, COUPON_BODY)])
def test_percent_discounts_stop_at_one_hundred_percent(
    api_client: TestClient, staff_headers: dict[str, str], url: str, body: dict[str, str | int]
) -> None:
    response = api_client.post(
        url, json={**body, 'discount_value': PERCENT_OVER_LIMIT}, headers=staff_headers
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json() == {
        'detail': codes.VALIDATION_FAILED,
        'fields': {'discount_value': ['error.validation_max_value']},
    }


@pytest.mark.parametrize(('url', 'body'), [(PROMOTIONS_URL, PROMOTION_BODY), (COUPONS_URL, COUPON_BODY)])
def test_fixed_amount_discounts_are_cents_not_basis_points(
    api_client: TestClient, staff_headers: dict[str, str], url: str, body: dict[str, str | int]
) -> None:
    fixed = {**body, 'discount_kind': 'FIXED_AMOUNT', 'discount_value': FIXED_DISCOUNT_CENTS}

    assert api_client.post(url, json=fixed, headers=staff_headers).status_code == (
        status.HTTP_501_NOT_IMPLEMENTED
    )


@pytest.mark.parametrize(
    ('url', 'field'),
    [
        (PRICES_URL, 'price_cents'),
        (PROMOTIONS_URL, 'discount_value'),
        (COUPONS_URL, 'max_redemptions'),
        (POLICIES_URL, 'max_units_per_cpf'),
        (POLICIES_URL, 'window_days'),
    ],
)
def test_integers_fit_their_integer_columns(
    api_client: TestClient, staff_headers: dict[str, str], url: str, field: str
) -> None:
    body = next(body for request_url, body in STAFF_REQUESTS if request_url == url)
    fixed_kind = {'discount_kind': 'FIXED_AMOUNT'} if 'discount_kind' in body else {}
    oversized = {**body, **fixed_kind, field: OVERSIZED_INTEGER}

    response = api_client.post(url, json=oversized, headers=staff_headers)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()['fields'] == {field: ['error.validation_max_value']}


@pytest.mark.parametrize('url', [PRICES_URL, PROMOTIONS_URL, COUPONS_URL])
@pytest.mark.parametrize('effective_to', [EFFECTIVE_FROM, EFFECTIVE_BEFORE_START])
def test_effective_periods_end_after_they_start(
    api_client: TestClient, staff_headers: dict[str, str], url: str, effective_to: str
) -> None:
    body = next(body for request_url, body in STAFF_REQUESTS if request_url == url)

    response = api_client.post(url, json={**body, 'effective_to': effective_to}, headers=staff_headers)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()['fields'] == {'effective_to': ['error.validation_min_value']}


def test_staff_inputs_reject_unknown_fields(api_client: TestClient, staff_headers: dict[str, str]) -> None:
    responses = [
        api_client.post(url, json={**body, 'created_by': str(uuid.uuid4())}, headers=staff_headers)
        for url, body in STAFF_REQUESTS
    ]

    assert [response.status_code for response in responses] == [status.HTTP_400_BAD_REQUEST] * len(
        STAFF_REQUESTS
    )
    assert all(
        response.json()['fields'] == {'created_by': ['error.validation_invalid']} for response in responses
    )


class PmcBlockedPricingService:
    """Stand-in for the injected query service whose medication policy requires a missing PMC."""

    def get_public_price(self, *, product_id: uuid.UUID) -> PublicPriceDTO:
        raise PmcRequiredError(product_id, PHARMACY_STATE)

    def quote_for_address(
        self,
        *,
        customer_id: uuid.UUID,
        address_id: uuid.UUID,
        lines: Sequence[QuoteLineInput],
        coupon_code: str | None,
    ) -> PriceQuoteDTO:
        raise PmcRequiredError(lines[0].product_id, PHARMACY_STATE)


def test_a_required_missing_pmc_answers_the_same_status_on_both_routes(
    api_client: TestClient, customer_headers: dict[str, str]
) -> None:
    assert isinstance(api_client.app, FastAPI)
    api_client.app.dependency_overrides[pricing_routes.pricing_query_service] = PmcBlockedPricingService

    public = api_client.get(PUBLIC_PRICE_URL.format(product_id=PRODUCT_ID))
    quote = api_client.post(QUOTES_URL, json=QUOTE_BODY, headers=customer_headers)

    assert public.status_code == quote.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert public.json() == quote.json() == {'detail': PmcRequiredError.code}
