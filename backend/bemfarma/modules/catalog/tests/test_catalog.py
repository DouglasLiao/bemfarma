import uuid
from datetime import date

import pytest
from django.test import Client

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
from bemfarma.shared.money import Money

pytestmark = pytest.mark.django_db


def test_product_fields_are_normalized() -> None:
    product = create_product(product=product_input())

    assert (product.sku_code, product.label_classification, product.product_type) == (
        'SYN-0001',
        'OTC',
        'GENERIC',
    )
    assert get_product(product_id=product.id) == product


@pytest.mark.parametrize(
    'overrides', [{'ean': '0000000000018'}, {'label_classification': 'blue'}, {'name': ' '}]
)
def test_invalid_products_are_rejected(overrides: dict[str, str]) -> None:
    with pytest.raises(InvalidProductError):
        create_product(product=product_input(**overrides))


@pytest.mark.parametrize('overrides', [{'ean': '0000000000024'}, {'sku_code': 'SYN-0002'}])
def test_duplicate_sku_or_ean_is_rejected(overrides: dict[str, str]) -> None:
    create_product(product=product_input())

    with pytest.raises(DuplicateProductError):
        create_product(product=product_input(**overrides))


def test_pmc_lookup_uses_state_and_effective_period() -> None:
    product = create_product(product=product_input())
    record_pmc(
        product_id=product.id,
        state='sp',
        max_price_cents=1890,
        source=PMC_SOURCE,
        effective_from=PERIOD_START,
        effective_to=PERIOD_SPLIT,
    )
    record_pmc(
        product_id=product.id,
        state='SP',
        max_price_cents=1990,
        source=PMC_SOURCE,
        effective_from=PERIOD_SPLIT,
    )

    first_half = get_applicable_pmc(product_id=product.id, state='SP', on_date=date(2027, 6, 30))
    second_half = get_applicable_pmc(product_id=product.id, state='SP', on_date=PERIOD_SPLIT)

    assert first_half is not None and first_half.max_price == Money(1890)
    assert second_half is not None and second_half.max_price == Money(1990)
    assert get_applicable_pmc(product_id=product.id, state='RJ', on_date=PERIOD_SPLIT) is None
    assert get_applicable_pmc(product_id=product.id, state='SP', on_date=date(2026, 12, 31)) is None


def test_overlapping_pmc_periods_are_rejected() -> None:
    product = create_product(product=product_input())
    record_pmc(
        product_id=product.id,
        state='SP',
        max_price_cents=1890,
        source=PMC_SOURCE,
        effective_from=PERIOD_START,
    )

    with pytest.raises(OverlappingPmcPeriodError):
        record_pmc(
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
    state: str, cents: int, source: str, effective_to: date | None
) -> None:
    product = create_product(product=product_input())

    with pytest.raises(InvalidPmcError):
        record_pmc(
            product_id=product.id,
            state=state,
            max_price_cents=cents,
            source=source,
            effective_from=PERIOD_START,
            effective_to=effective_to,
        )


def test_pmc_for_unknown_product_is_rejected() -> None:
    with pytest.raises(ProductNotFoundError):
        record_pmc(
            product_id=uuid.uuid4(),
            state='SP',
            max_price_cents=100,
            source=PMC_SOURCE,
            effective_from=PERIOD_START,
        )


def test_public_api_lists_only_active_products(client: Client) -> None:
    active = create_product(product=product_input())
    inactive = create_product(product=product_input(sku_code='SYN-0002', ean='0000000000024', name='Zeta'))
    Product.objects.filter(id=inactive.id).update(is_active=False)

    listing = client.get('/api/v1/catalog/products/', {'limit': 10})
    detail = client.get(f'/api/v1/catalog/products/{active.id}/')
    hidden = client.get(f'/api/v1/catalog/products/{inactive.id}/')

    assert listing.status_code == 200
    body = listing.json()
    assert body['count'] == 1
    assert [item['id'] for item in body['results']] == [str(active.id)]
    assert detail.json()['ean'] == '0000000000017'
    assert hidden.status_code == 404
    assert hidden.json() == {'code': 'error.catalog_product_not_found'}


def test_public_api_validates_pagination(client: Client) -> None:
    assert client.get('/api/v1/catalog/products/', {'limit': 1000}).status_code == 400
