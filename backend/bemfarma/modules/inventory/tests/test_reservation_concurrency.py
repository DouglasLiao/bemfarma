"""Competing reservations against PostgreSQL, one database connection per thread."""

import uuid
from collections.abc import Callable, Sequence
from datetime import date
from functools import partial

import pytest

from bemfarma.modules.inventory.models import Reservation, StockItem
from bemfarma.modules.inventory.services import (
    InsufficientStockError,
    ReservationDTO,
    ReservationRequestLine,
    reserve,
)
from bemfarma.modules.inventory.tests.concurrency import run_at_barrier
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE
from bemfarma.modules.inventory.tests.factories import create_batch

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.concurrency]


def reservation_call(lines: Sequence[ReservationRequestLine]) -> Callable[[], ReservationDTO]:
    return partial(reserve, order_id=uuid.uuid4(), lines=lines, minimum_expiry_date=DELIVERY_DATE)


def successes(outcomes: Sequence[object]) -> int:
    return sum(isinstance(outcome, ReservationDTO) for outcome in outcomes)


def test_two_checkouts_for_the_last_unit_yield_exactly_one_reservation() -> None:
    sku_id = uuid.uuid4()
    batch = create_batch(sku_id=sku_id, expires_at=date(2027, 6, 30), quantity_on_hand=1)
    line = [ReservationRequestLine(sku_id, 1)]

    outcomes = run_at_barrier([reservation_call(line), reservation_call(line)])

    assert successes(outcomes) == 1
    assert sum(isinstance(outcome, InsufficientStockError) for outcome in outcomes) == 1
    batch.refresh_from_db()
    assert batch.quantity_reserved == 1
    assert Reservation.objects.count() == 1


def test_competing_demand_across_batches_never_oversells() -> None:
    sku_id = uuid.uuid4()
    create_batch(sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=2)
    create_batch(sku_id=sku_id, expires_at=date(2027, 9, 30), quantity_on_hand=3)
    line = [ReservationRequestLine(sku_id, 1)]

    outcomes = run_at_barrier([reservation_call(line) for _ in range(8)])

    assert successes(outcomes) == 5
    reserved = [batch.quantity_reserved for batch in StockItem.objects.filter(sku_id=sku_id)]
    assert sorted(reserved) == [2, 3]


def test_opposite_line_order_does_not_deadlock() -> None:
    sku_a, sku_b = uuid.uuid4(), uuid.uuid4()
    create_batch(sku_id=sku_a, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    create_batch(sku_id=sku_b, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    forward = [ReservationRequestLine(sku_a, 1), ReservationRequestLine(sku_b, 1)]
    backward = [ReservationRequestLine(sku_b, 1), ReservationRequestLine(sku_a, 1)]

    outcomes = run_at_barrier([reservation_call(lines) for lines in [forward, backward] * 3])

    assert successes(outcomes) == 6
    reserved = [batch.quantity_reserved for batch in StockItem.objects.filter(sku_id__in=[sku_a, sku_b])]
    assert reserved == [6, 6]


def test_multi_item_shortage_under_contention_leaves_no_partial_allocation() -> None:
    plentiful, scarce = uuid.uuid4(), uuid.uuid4()
    plentiful_batch = create_batch(sku_id=plentiful, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    create_batch(sku_id=scarce, expires_at=date(2027, 6, 30), quantity_on_hand=1)
    lines = [ReservationRequestLine(plentiful, 2), ReservationRequestLine(scarce, 1)]

    outcomes = run_at_barrier([reservation_call(lines) for _ in range(3)])

    assert successes(outcomes) == 1
    plentiful_batch.refresh_from_db()
    assert plentiful_batch.quantity_reserved == 2
