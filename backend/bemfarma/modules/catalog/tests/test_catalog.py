import logging
import uuid
from datetime import date
from http import HTTPStatus

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from bemfarma.modules.catalog.api import routes as catalog_routes
from bemfarma.modules.catalog.dtos import ProductDTO, ProductPage
from bemfarma.modules.catalog.models import Product
from bemfarma.modules.catalog.services import (
    DuplicateProductError,
    InvalidPmcError,
    InvalidProductError,
    OverlappingPmcPeriodError,
    ProductNotFoundError,
    create_product,
    get_applicable_pmc,
    get_product,
    record_pmc,
)
from bemfarma.modules.catalog.tests.constants import PERIOD_SPLIT, PERIOD_START, PMC_SOURCE
from bemfarma.modules.catalog.tests.factories import product_input
from bemfarma.platform.database import atomic
from bemfarma.shared.money import Money


def test_product_fields_are_normalized(session: Session) -> None:
    product = create_product(session, product=product_input())

    assert (product.sku_code, product.label_classification, product.product_type) == (
        'SYN-0001',
        'OTC',
        'GENERIC',
    )
    assert get_product(session, product_id=product.id) == product


@pytest.mark.parametrize(
    'overrides', [{'ean': '0000000000018'}, {'label_classification': 'blue'}, {'name': ' '}]
)
def test_invalid_products_are_rejected(session: Session, overrides: dict[str, str]) -> None:
    with pytest.raises(InvalidProductError):
        create_product(session, product=product_input(**overrides))


@pytest.mark.parametrize('overrides', [{'ean': '0000000000024'}, {'sku_code': 'SYN-0002'}])
def test_duplicate_sku_or_ean_is_rejected(session: Session, overrides: dict[str, str]) -> None:
    create_product(session, product=product_input())

    with pytest.raises(DuplicateProductError):
        create_product(session, product=product_input(**overrides))


def test_pmc_lookup_uses_state_and_effective_period(session: Session) -> None:
    product = create_product(session, product=product_input())
    record_pmc(
        session,
        product_id=product.id,
        state='sp',
        max_price_cents=1890,
        source=PMC_SOURCE,
        effective_from=PERIOD_START,
        effective_to=PERIOD_SPLIT,
    )
    record_pmc(
        session,
        product_id=product.id,
        state='SP',
        max_price_cents=1990,
        source=PMC_SOURCE,
        effective_from=PERIOD_SPLIT,
    )

    first_half = get_applicable_pmc(session, product_id=product.id, state='SP', on_date=date(2027, 6, 30))
    second_half = get_applicable_pmc(session, product_id=product.id, state='SP', on_date=PERIOD_SPLIT)

    assert first_half is not None and first_half.max_price == Money(1890)
    assert second_half is not None and second_half.max_price == Money(1990)
    assert get_applicable_pmc(session, product_id=product.id, state='RJ', on_date=PERIOD_SPLIT) is None
    assert get_applicable_pmc(session, product_id=product.id, state='SP', on_date=date(2026, 12, 31)) is None


def test_overlapping_pmc_periods_are_rejected(session: Session) -> None:
    product = create_product(session, product=product_input())
    record_pmc(
        session,
        product_id=product.id,
        state='SP',
        max_price_cents=1890,
        source=PMC_SOURCE,
        effective_from=PERIOD_START,
    )

    with pytest.raises(OverlappingPmcPeriodError):
        record_pmc(
            session,
            product_id=product.id,
            state='SP',
            max_price_cents=1990,
            source=PMC_SOURCE,
            effective_from=PERIOD_SPLIT,
        )


@pytest.mark.parametrize(
    ('state', 'cents', 'source', 'effective_to'),
    [
        ('XX', 100, PMC_SOURCE, None),
        ('SP', 0, PMC_SOURCE, None),
        ('SP', 100, ' ', None),
        ('SP', 100, PMC_SOURCE, PERIOD_START),
    ],
)
def test_invalid_pmc_entries_are_rejected(
    session: Session, state: str, cents: int, source: str, effective_to: date | None
) -> None:
    product = create_product(session, product=product_input())

    with pytest.raises(InvalidPmcError):
        record_pmc(
            session,
            product_id=product.id,
            state=state,
            max_price_cents=cents,
            source=source,
            effective_from=PERIOD_START,
            effective_to=effective_to,
        )


def test_pmc_for_unknown_product_is_rejected(session: Session) -> None:
    with pytest.raises(ProductNotFoundError):
        record_pmc(
            session,
            product_id=uuid.uuid4(),
            state='SP',
            max_price_cents=100,
            source=PMC_SOURCE,
            effective_from=PERIOD_START,
        )


def test_public_api_lists_only_active_products(session: Session, api_client: TestClient) -> None:
    active = create_product(session, product=product_input())
    inactive = create_product(
        session, product=product_input(sku_code='SYN-0002', ean='0000000000024', name='Zeta')
    )
    with atomic(session):
        session.execute(update(Product).where(Product.id == inactive.id).values(is_active=False))

    listing = api_client.get('/api/v1/catalog/products/', params={'limit': 10})
    detail = api_client.get(f'/api/v1/catalog/products/{active.id}/')
    hidden = api_client.get(f'/api/v1/catalog/products/{inactive.id}/')

    assert listing.status_code == HTTPStatus.OK
    body = listing.json()
    assert body['detail'] == 'success.catalog_products_listed'
    assert body['data']['count'] == 1
    assert [item['id'] for item in body['data']['results']] == [str(active.id)]
    assert detail.json()['detail'] == 'success.catalog_product_retrieved'
    assert detail.json()['data']['ean'] == '0000000000017'
    assert hidden.status_code == HTTPStatus.NOT_FOUND
    assert hidden.json() == {'detail': 'error.catalog_product_not_found'}


def test_public_api_reports_validation_codes_per_field(api_client: TestClient) -> None:
    response = api_client.get('/api/v1/catalog/products/', params={'limit': 1000, 'offset': -1})

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {
        'detail': 'error.validation_failed',
        'fields': {'limit': ['error.validation_max_value'], 'offset': ['error.validation_min_value']},
    }


def test_public_api_reports_framework_errors_as_codes(api_client: TestClient) -> None:
    response = api_client.post('/api/v1/catalog/products/')

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert response.json() == {'detail': 'error.method_not_allowed'}
    assert 'GET' in response.headers['Allow']


def test_adjacent_pmc_periods_are_allowed_but_containing_ones_are_not(session: Session) -> None:
    product = create_product(session, product=product_input())
    record_pmc(
        session,
        product_id=product.id,
        state='SP',
        max_price_cents=1990,
        source=PMC_SOURCE,
        effective_from=PERIOD_SPLIT,
    )
    record_pmc(
        session,
        product_id=product.id,
        state='SP',
        max_price_cents=1890,
        source=PMC_SOURCE,
        effective_from=PERIOD_START,
        effective_to=PERIOD_SPLIT,
    )

    with pytest.raises(OverlappingPmcPeriodError):
        record_pmc(
            session,
            product_id=product.id,
            state='SP',
            max_price_cents=1790,
            source=PMC_SOURCE,
            effective_from=date(2026, 6, 1),
            effective_to=date(2027, 2, 1),
        )
    record_pmc(
        session,
        product_id=product.id,
        state='RJ',
        max_price_cents=1790,
        source=PMC_SOURCE,
        effective_from=PERIOD_START,
    )


class MissingProductService:
    """Stand-in for the injected catalog service, proving routes depend on the interface only."""

    def list_active_products(self, *, limit: int, offset: int) -> ProductPage:
        return ProductPage(items=(), total=0, limit=limit, offset=offset)

    def get_product(self, *, product_id: uuid.UUID) -> ProductDTO:
        raise ProductNotFoundError(product_id)


def test_detail_route_translates_domain_error_from_injected_service(
    api_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    assert isinstance(api_client.app, FastAPI)
    api_client.app.dependency_overrides[catalog_routes.catalog_service] = MissingProductService

    with caplog.at_level(logging.WARNING, logger=catalog_routes.__name__):
        response = api_client.get(f'/api/v1/catalog/products/{uuid.uuid4()}/')

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'error.catalog_product_not_found'}
    route_events = [
        record.getMessage() for record in caplog.records if record.name == catalog_routes.__name__
    ]
    assert route_events == ['catalog.product_retrieval_failed']
