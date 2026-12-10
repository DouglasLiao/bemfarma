"""Races between consumption, release, expiration, and new reservations on PostgreSQL."""

import uuid
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from functools import partial

import pytest
from django.utils import timezone

from bemfarma.modules.inventory.models import Reservation, ReservationStatus, StockItem
from bemfarma.modules.inventory.services import (
    ReservationDTO,
    ReservationNotActiveError,
    ReservationRequestLine,
    consume_reservation,
    expire_reservations,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.tests.concurrency import run_at_barrier
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE
from bemfarma.modules.inventory.tests.factories import create_batch

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.concurrency]


def reserve_units(batch: StockItem, quantity: int) -> ReservationDTO:
    return reserve(
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(batch.sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
    )


def stock(batch: StockItem) -> tuple[int, int]:
    batch.refresh_from_db()
    return batch.quantity_on_hand, batch.quantity_reserved


def transitions(outcomes: Sequence[object]) -> list[str]:
    return [outcome.status for outcome in outcomes if isinstance(outcome, ReservationDTO)]


def test_consume_and_release_race_has_exactly_one_winner() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 2)
    calls: list[Callable[[], ReservationDTO]] = [
        partial(consume_reservation, reservation_id=reservation.id),
        partial(release_reservation, reservation_id=reservation.id),
    ]

    outcomes = run_at_barrier(calls)

    winners = transitions(outcomes)
    assert len(winners) == 1
    assert sum(isinstance(outcome, ReservationNotActiveError) for outcome in outcomes) == 1
    expected_stock = {ReservationStatus.CONSUMED: (3, 0), ReservationStatus.RELEASED: (5, 0)}
    assert stock(batch) == expected_stock[ReservationStatus(winners[0])]


def test_release_and_expiration_race_returns_stock_once() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 2)
    Reservation.objects.filter(id=reservation.id).update(expires_at=timezone.now() - timedelta(seconds=1))
    calls: list[Callable[[], ReservationDTO | int]] = [
        partial(release_reservation, reservation_id=reservation.id),
        expire_reservations,
    ]

    outcomes = run_at_barrier(calls)

    released = transitions(outcomes)
    expired = sum(outcome for outcome in outcomes if isinstance(outcome, int))
    assert len(released) + expired == 1
    assert stock(batch) == (5, 0)
    assert Reservation.objects.get(id=reservation.id).status in {
        ReservationStatus.RELEASED,
        ReservationStatus.EXPIRED,
    }


def test_concurrent_expiration_workers_expire_each_reservation_once() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=20)
    reservations = [reserve_units(batch, 1) for _ in range(10)]
    Reservation.objects.filter(id__in=[r.id for r in reservations]).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )

    outcomes = run_at_barrier([expire_reservations for _ in range(4)])

    assert sum(outcome for outcome in outcomes if isinstance(outcome, int)) == 10
    assert stock(batch) == (20, 0)
    assert set(Reservation.objects.values_list('status', flat=True)) == {ReservationStatus.EXPIRED}


def test_released_unit_can_be_reserved_by_a_competing_checkout() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=1)
    reservation = reserve_units(batch, 1)
    calls: list[Callable[[], ReservationDTO]] = [
        partial(release_reservation, reservation_id=reservation.id),
        partial(reserve_units, batch, 1),
    ]

    outcomes = run_at_barrier(calls)

    assert transitions(outcomes)[0] == ReservationStatus.RELEASED
    on_hand, reserved = stock(batch)
    assert on_hand == 1
    assert reserved in {0, 1}
    assert reserved == Reservation.objects.filter(status=ReservationStatus.ACTIVE).count()
