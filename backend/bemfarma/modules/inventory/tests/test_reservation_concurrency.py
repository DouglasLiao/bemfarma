"""Competing reservations against PostgreSQL, one database connection per thread."""

import threading
import uuid
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date

import pytest
from django.db import connection

from bemfarma.modules.inventory.models import Reservation, StockItem
from bemfarma.modules.inventory.services import (
    InsufficientStockError,
    ReservationDTO,
    ReservationRequestLine,
    reserve,
)
from bemfarma.modules.inventory.tests.factories import create_batch

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.concurrency]

DELIVERY_DATE = date(2027, 1, 15)
BARRIER_TIMEOUT_SECONDS = 10
RESULT_TIMEOUT_SECONDS = 30


@dataclass(frozen=True, slots=True)
class Outcome:
    reservation: ReservationDTO | None
    shortage: InsufficientStockError | None


def run_concurrently(requests: Sequence[Sequence[ReservationRequestLine]]) -> list[Outcome]:
    """Start every reservation at the same barrier, each thread using its own connection."""
    barrier = threading.Barrier(len(requests), timeout=BARRIER_TIMEOUT_SECONDS)

    def attempt(lines: Sequence[ReservationRequestLine]) -> Outcome:
        try:
            barrier.wait()
            try:
                dto = reserve(order_id=uuid.uuid4(), lines=lines, minimum_expiry_date=DELIVERY_DATE)
            except InsufficientStockError as shortage:
                return Outcome(None, shortage)
            return Outcome(dto, None)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=len(requests)) as pool:
        futures = [pool.submit(attempt, lines) for lines in requests]
        return [future.result(timeout=RESULT_TIMEOUT_SECONDS) for future in futures]


def test_two_checkouts_for_the_last_unit_yield_exactly_one_reservation() -> None:
    sku_id = uuid.uuid4()
    batch = create_batch(sku_id=sku_id, expires_at=date(2027, 6, 30), quantity_on_hand=1)
    line = [ReservationRequestLine(sku_id, 1)]

    outcomes = run_concurrently([line, line])

    assert sum(outcome.reservation is not None for outcome in outcomes) == 1
    assert sum(outcome.shortage is not None for outcome in outcomes) == 1
    batch.refresh_from_db()
    assert batch.quantity_reserved == 1
    assert Reservation.objects.count() == 1


def test_competing_demand_across_batches_never_oversells() -> None:
    sku_id = uuid.uuid4()
    create_batch(sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=2)
    create_batch(sku_id=sku_id, expires_at=date(2027, 9, 30), quantity_on_hand=3)
    line = [ReservationRequestLine(sku_id, 1)]

    outcomes = run_concurrently([line] * 8)

    assert sum(outcome.reservation is not None for outcome in outcomes) == 5
    reserved = [batch.quantity_reserved for batch in StockItem.objects.filter(sku_id=sku_id)]
    assert sorted(reserved) == [2, 3]


def test_opposite_line_order_does_not_deadlock() -> None:
    sku_a, sku_b = uuid.uuid4(), uuid.uuid4()
    create_batch(sku_id=sku_a, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    create_batch(sku_id=sku_b, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    forward = [ReservationRequestLine(sku_a, 1), ReservationRequestLine(sku_b, 1)]
    backward = [ReservationRequestLine(sku_b, 1), ReservationRequestLine(sku_a, 1)]

    outcomes = run_concurrently([forward, backward] * 3)

    assert all(outcome.reservation is not None for outcome in outcomes)
    reserved = [batch.quantity_reserved for batch in StockItem.objects.filter(sku_id__in=[sku_a, sku_b])]
    assert reserved == [6, 6]


def test_multi_item_shortage_under_contention_leaves_no_partial_allocation() -> None:
    plentiful, scarce = uuid.uuid4(), uuid.uuid4()
    plentiful_batch = create_batch(sku_id=plentiful, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    create_batch(sku_id=scarce, expires_at=date(2027, 6, 30), quantity_on_hand=1)
    lines = [ReservationRequestLine(plentiful, 2), ReservationRequestLine(scarce, 1)]

    outcomes = run_concurrently([lines, lines, lines])

    assert sum(outcome.reservation is not None for outcome in outcomes) == 1
    plentiful_batch.refresh_from_db()
    assert plentiful_batch.quantity_reserved == 2
