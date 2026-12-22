"""Competing reservations against PostgreSQL, one database session per thread."""

import uuid
from collections.abc import Callable, Sequence
from datetime import date
from functools import partial

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.models import Reservation, StockItem
from bemfarma.modules.inventory.services import (
    InsufficientStockError,
    InvalidReservationRequestError,
    ReservationDTO,
    ReservationRequestLine,
    reserve,
)
from bemfarma.modules.inventory.tests.concurrency import run_at_barrier
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE, RESERVATION_TTL
from bemfarma.modules.inventory.tests.factories import create_batch, stock
from bemfarma.platform.database import SessionFactory, atomic

pytestmark = pytest.mark.concurrency


def reservation_call(lines: Sequence[ReservationRequestLine]) -> Callable[[Session], ReservationDTO]:
    return partial(
        reserve,
        order_id=uuid.uuid4(),
        lines=lines,
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    )


def successes(outcomes: Sequence[object]) -> int:
    return sum(isinstance(outcome, ReservationDTO) for outcome in outcomes)


def reserved_by_sku(session: Session, sku_ids: Sequence[uuid.UUID]) -> list[int]:
    with atomic(session):
        return list(
            session.scalars(
                select(StockItem.quantity_reserved)
                .where(StockItem.sku_id.in_(sku_ids))
                .order_by(StockItem.quantity_reserved)
            )
        )


def test_two_checkouts_for_the_last_unit_yield_exactly_one_reservation(
    committed_sessions: SessionFactory,
) -> None:
    sku_id = uuid.uuid4()
    with committed_sessions() as session:
        batch = create_batch(session, sku_id=sku_id, expires_at=date(2027, 6, 30), quantity_on_hand=1)
    line = [ReservationRequestLine(sku_id, 1)]

    outcomes = run_at_barrier(committed_sessions, [reservation_call(line), reservation_call(line)])

    assert successes(outcomes) == 1
    assert sum(isinstance(outcome, InsufficientStockError) for outcome in outcomes) == 1
    with committed_sessions() as session:
        assert stock(session, batch)[1] == 1
        with atomic(session):
            assert session.scalar(select(func.count()).select_from(Reservation)) == 1


def test_competing_demand_across_batches_never_oversells(committed_sessions: SessionFactory) -> None:
    sku_id = uuid.uuid4()
    with committed_sessions() as session:
        create_batch(session, sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=2)
        create_batch(session, sku_id=sku_id, expires_at=date(2027, 9, 30), quantity_on_hand=3)
    line = [ReservationRequestLine(sku_id, 1)]

    outcomes = run_at_barrier(committed_sessions, [reservation_call(line) for _ in range(8)])

    assert successes(outcomes) == 5
    with committed_sessions() as session:
        assert reserved_by_sku(session, [sku_id]) == [2, 3]


def test_opposite_line_order_does_not_deadlock(committed_sessions: SessionFactory) -> None:
    sku_a, sku_b = uuid.uuid4(), uuid.uuid4()
    with committed_sessions() as session:
        create_batch(session, sku_id=sku_a, expires_at=date(2027, 6, 30), quantity_on_hand=10)
        create_batch(session, sku_id=sku_b, expires_at=date(2027, 6, 30), quantity_on_hand=10)
    forward = [ReservationRequestLine(sku_a, 1), ReservationRequestLine(sku_b, 1)]
    backward = [ReservationRequestLine(sku_b, 1), ReservationRequestLine(sku_a, 1)]

    outcomes = run_at_barrier(
        committed_sessions, [reservation_call(lines) for lines in [forward, backward] * 3]
    )

    assert successes(outcomes) == 6
    with committed_sessions() as session:
        assert reserved_by_sku(session, [sku_a, sku_b]) == [6, 6]


def test_multi_item_shortage_under_contention_leaves_no_partial_allocation(
    committed_sessions: SessionFactory,
) -> None:
    plentiful, scarce = uuid.uuid4(), uuid.uuid4()
    with committed_sessions() as session:
        plentiful_batch = create_batch(
            session, sku_id=plentiful, expires_at=date(2027, 6, 30), quantity_on_hand=10
        )
        create_batch(session, sku_id=scarce, expires_at=date(2027, 6, 30), quantity_on_hand=1)
    lines = [ReservationRequestLine(plentiful, 2), ReservationRequestLine(scarce, 1)]

    outcomes = run_at_barrier(committed_sessions, [reservation_call(lines) for _ in range(3)])

    assert successes(outcomes) == 1
    with committed_sessions() as session:
        assert stock(session, plentiful_batch)[1] == 2


def test_concurrent_reserves_for_one_order_hold_a_single_active_reservation(
    committed_sessions: SessionFactory,
) -> None:
    sku_a, sku_b = uuid.uuid4(), uuid.uuid4()
    with committed_sessions() as session:
        batch_a = create_batch(session, sku_id=sku_a, expires_at=date(2027, 6, 30), quantity_on_hand=5)
        batch_b = create_batch(session, sku_id=sku_b, expires_at=date(2027, 6, 30), quantity_on_hand=5)
    order_id = uuid.uuid4()
    # Different SKUs, so neither call waits on the other's batch locks before inserting.
    calls = [
        partial(
            reserve,
            order_id=order_id,
            lines=[ReservationRequestLine(sku_id, 1)],
            minimum_expiry_date=DELIVERY_DATE,
            reservation_ttl=RESERVATION_TTL,
        )
        for sku_id in (sku_a, sku_b)
    ]

    outcomes = run_at_barrier(committed_sessions, calls)

    assert successes(outcomes) == 1
    assert sum(isinstance(outcome, InvalidReservationRequestError) for outcome in outcomes) == 1
    with committed_sessions() as session:
        assert stock(session, batch_a)[1] + stock(session, batch_b)[1] == 1
        with atomic(session):
            assert session.scalar(select(func.count()).select_from(Reservation)) == 1
