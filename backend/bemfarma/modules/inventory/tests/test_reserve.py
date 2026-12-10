import uuid
from datetime import date

import pytest
from django.db import IntegrityError, transaction

from bemfarma.modules.inventory.models import Reservation, ReservationStatus, StockItem
from bemfarma.modules.inventory.services import (
    InsufficientStockError,
    ReservationRequestLine,
    get_available_quantity,
    reserve,
)
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE
from bemfarma.modules.inventory.tests.factories import create_batch

pytestmark = pytest.mark.django_db


def test_reserve_allocates_fefo_across_batches() -> None:
    sku_id = uuid.uuid4()
    late = create_batch(sku_id=sku_id, expires_at=date(2027, 12, 31), quantity_on_hand=10)
    early = create_batch(sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=3)

    reservation = reserve(
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(sku_id, 5)],
        minimum_expiry_date=DELIVERY_DATE,
    )

    assert reservation.status == ReservationStatus.ACTIVE
    assert [(a.stock_item_id, a.quantity) for a in reservation.allocations] == [(early.id, 3), (late.id, 2)]
    early.refresh_from_db()
    late.refresh_from_db()
    assert (early.quantity_reserved, late.quantity_reserved) == (3, 2)
    assert get_available_quantity(sku_id=sku_id, minimum_expiry_date=DELIVERY_DATE) == 8


def test_reserve_ignores_batches_expiring_within_delivery_window() -> None:
    sku_id = uuid.uuid4()
    create_batch(sku_id=sku_id, expires_at=DELIVERY_DATE, quantity_on_hand=10)
    eligible = create_batch(sku_id=sku_id, expires_at=date(2027, 6, 30), quantity_on_hand=1)

    reservation = reserve(
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(sku_id, 1)],
        minimum_expiry_date=DELIVERY_DATE,
    )

    assert [a.stock_item_id for a in reservation.allocations] == [eligible.id]
    with pytest.raises(InsufficientStockError):
        reserve(
            order_id=uuid.uuid4(),
            lines=[ReservationRequestLine(sku_id, 1)],
            minimum_expiry_date=DELIVERY_DATE,
        )


def test_shortage_in_one_line_rolls_back_every_allocation() -> None:
    available_sku, scarce_sku = uuid.uuid4(), uuid.uuid4()
    available = create_batch(sku_id=available_sku, expires_at=date(2027, 6, 30), quantity_on_hand=5)
    create_batch(sku_id=scarce_sku, expires_at=date(2027, 6, 30), quantity_on_hand=1)

    with pytest.raises(InsufficientStockError) as raised:
        reserve(
            order_id=uuid.uuid4(),
            lines=[ReservationRequestLine(available_sku, 2), ReservationRequestLine(scarce_sku, 2)],
            minimum_expiry_date=DELIVERY_DATE,
        )

    assert raised.value.sku_id == scarce_sku
    available.refresh_from_db()
    assert available.quantity_reserved == 0
    assert not Reservation.objects.exists()


def test_database_rejects_reserving_more_than_on_hand() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        StockItem.objects.filter(id=batch.id).update(quantity_reserved=2)
