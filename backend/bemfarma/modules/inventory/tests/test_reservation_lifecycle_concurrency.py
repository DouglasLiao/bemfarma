"""Races between consumption, release, expiration, and new reservations on PostgreSQL."""

import uuid
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from functools import partial

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.constants import ReservationStatus
from bemfarma.modules.inventory.models import Reservation, StockItem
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
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE, RESERVATION_TTL
from bemfarma.modules.inventory.tests.factories import create_batch, stock
from bemfarma.platform.database import SessionFactory, atomic
from bemfarma.platform.persistence import utc_now

pytestmark = pytest.mark.concurrency


def reserve_units(session: Session, batch: StockItem, quantity: int) -> ReservationDTO:
    return reserve(
        session,
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(batch.sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    )


def make_overdue(session: Session, reservation_ids: Sequence[uuid.UUID]) -> None:
    with atomic(session):
        session.execute(
            update(Reservation)
            .where(Reservation.id.in_(reservation_ids))
            .values(expires_at=utc_now() - timedelta(seconds=1))
        )


def statuses(session: Session) -> list[str]:
    with atomic(session):
        return list(session.scalars(select(Reservation.status)))


def transitions(outcomes: Sequence[object]) -> list[str]:
    return [outcome.status for outcome in outcomes if isinstance(outcome, ReservationDTO)]


def test_consume_and_release_race_has_exactly_one_winner(committed_sessions: SessionFactory) -> None:
    with committed_sessions() as session:
        batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
        reservation = reserve_units(session, batch, 2)
    calls: list[Callable[[Session], ReservationDTO]] = [
        partial(consume_reservation, reservation_id=reservation.id),
        partial(release_reservation, reservation_id=reservation.id),
    ]

    outcomes = run_at_barrier(committed_sessions, calls)

    winners = transitions(outcomes)
    assert len(winners) == 1
    assert sum(isinstance(outcome, ReservationNotActiveError) for outcome in outcomes) == 1
    expected_stock = {ReservationStatus.CONSUMED: (3, 0), ReservationStatus.RELEASED: (5, 0)}
    with committed_sessions() as session:
        assert stock(session, batch) == expected_stock[ReservationStatus(winners[0])]


def test_release_and_expiration_race_returns_stock_once(committed_sessions: SessionFactory) -> None:
    with committed_sessions() as session:
        batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
        reservation = reserve_units(session, batch, 2)
        make_overdue(session, [reservation.id])
    calls: list[Callable[[Session], ReservationDTO | int]] = [
        partial(release_reservation, reservation_id=reservation.id),
        expire_reservations,
    ]

    outcomes = run_at_barrier(committed_sessions, calls)

    released = transitions(outcomes)
    expired = sum(outcome for outcome in outcomes if isinstance(outcome, int))
    assert len(released) + expired == 1
    with committed_sessions() as session:
        assert stock(session, batch) == (5, 0)
        assert statuses(session)[0] in {ReservationStatus.RELEASED, ReservationStatus.EXPIRED}


def test_concurrent_expiration_workers_expire_each_reservation_once(
    committed_sessions: SessionFactory,
) -> None:
    with committed_sessions() as session:
        batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=20)
        reservations = [reserve_units(session, batch, 1) for _ in range(10)]
        make_overdue(session, [reservation.id for reservation in reservations])

    outcomes = run_at_barrier(committed_sessions, [expire_reservations for _ in range(4)])

    assert sum(outcome for outcome in outcomes if isinstance(outcome, int)) == 10
    with committed_sessions() as session:
        assert stock(session, batch) == (20, 0)
        assert set(statuses(session)) == {ReservationStatus.EXPIRED}


def test_released_unit_can_be_reserved_by_a_competing_checkout(committed_sessions: SessionFactory) -> None:
    with committed_sessions() as session:
        batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=1)
        reservation = reserve_units(session, batch, 1)
    calls: list[Callable[[Session], ReservationDTO]] = [
        partial(release_reservation, reservation_id=reservation.id),
        partial(reserve_units, batch=batch, quantity=1),
    ]

    outcomes = run_at_barrier(committed_sessions, calls)

    assert transitions(outcomes)[0] == ReservationStatus.RELEASED
    with committed_sessions() as session:
        on_hand, reserved = stock(session, batch)
        assert on_hand == 1
        assert reserved in {0, 1}
        with atomic(session):
            active = session.scalar(
                select(func.count())
                .select_from(Reservation)
                .where(Reservation.status == ReservationStatus.ACTIVE)
            )
        assert reserved == active
