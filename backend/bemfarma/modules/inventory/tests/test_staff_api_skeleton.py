"""Phase 1 skeleton: the owner-operated stock endpoints exist, are staff-only, and answer 501."""

from datetime import UTC, datetime

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import create_staff_user, register_customer
from bemfarma.modules.inventory.constants import EVENT_STOCK_RECEIVED, PUBLISHED_EVENTS, StockMovementKind
from bemfarma.modules.inventory.dtos import StockMovementDTO
from bemfarma.modules.inventory.events import stock_movement_event
from bemfarma.modules.inventory.tests.constants import (
    ADJUSTMENT_URL,
    AVAILABILITY_URL,
    BATCH_CODE,
    BATCH_EXPIRY,
    BATCHES_URL,
    CUSTOMER_CPF,
    CUSTOMER_EMAIL,
    DELIVERY_DATE,
    IDEMPOTENCY_KEY,
    LOGIN_URL,
    MOVEMENT_ID,
    RECEIPT_QUANTITY,
    RECEIPTS_URL,
    SKU_A,
    STAFF_EMAIL,
    STOCK_ITEM_ID,
    TEST_NAME,
    TEST_PASSWORD,
)
from bemfarma.platform.http import codes

RECEIPT_BODY = {
    'sku_id': str(SKU_A),
    'batch_code': BATCH_CODE,
    'expires_at': BATCH_EXPIRY.isoformat(),
    'quantity': RECEIPT_QUANTITY,
    'idempotency_key': str(IDEMPOTENCY_KEY),
}
ADJUSTMENT_BODY = {'quantity_delta': -1, 'reason': 'DAMAGE', 'idempotency_key': str(IDEMPOTENCY_KEY)}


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


def requests_for(client: TestClient, headers: dict[str, str]) -> list[int]:
    return [
        client.post(RECEIPTS_URL, json=RECEIPT_BODY, headers=headers).status_code,
        client.post(
            ADJUSTMENT_URL.format(stock_item_id=STOCK_ITEM_ID), json=ADJUSTMENT_BODY, headers=headers
        ).status_code,
        client.get(BATCHES_URL, headers=headers).status_code,
        client.get(
            AVAILABILITY_URL.format(sku_id=SKU_A),
            params={'delivery_date': DELIVERY_DATE.isoformat()},
            headers=headers,
        ).status_code,
    ]


def test_anonymous_requests_are_refused(api_client: TestClient) -> None:
    assert requests_for(api_client, {}) == [status.HTTP_401_UNAUTHORIZED] * 4


def test_customers_are_forbidden(api_client: TestClient, customer_headers: dict[str, str]) -> None:
    assert requests_for(api_client, customer_headers) == [status.HTTP_403_FORBIDDEN] * 4


def test_staff_reach_the_not_implemented_services(
    api_client: TestClient, staff_headers: dict[str, str]
) -> None:
    response = api_client.post(RECEIPTS_URL, json=RECEIPT_BODY, headers=staff_headers)

    assert response.json() == {'detail': codes.NOT_IMPLEMENTED}
    assert requests_for(api_client, staff_headers) == [status.HTTP_501_NOT_IMPLEMENTED] * 4


def test_receipts_validate_input_before_the_service(
    api_client: TestClient, staff_headers: dict[str, str]
) -> None:
    response = api_client.post(RECEIPTS_URL, json={**RECEIPT_BODY, 'quantity': 0}, headers=staff_headers)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()['fields'] == {'quantity': ['error.validation_min_value']}


def test_stock_events_are_declared_contracts() -> None:
    movement = StockMovementDTO(
        id=MOVEMENT_ID,
        stock_item_id=STOCK_ITEM_ID,
        sku_id=SKU_A,
        kind=StockMovementKind.RECEIPT,
        quantity_delta=RECEIPT_QUANTITY,
        reason=None,
        note='',
        actor_id=None,
        reference_id=IDEMPOTENCY_KEY,
        created_at=datetime(2027, 1, 1, tzinfo=UTC),
    )

    event = stock_movement_event(movement)

    assert (event.event_type, event.version) in PUBLISHED_EVENTS
    assert event.event_type == EVENT_STOCK_RECEIVED
    assert event.payload['quantity_delta'] == RECEIPT_QUANTITY
