import uuid
from datetime import date, timedelta
from typing import Protocol

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.constants import ReservationStatus
from bemfarma.modules.inventory.models import Reservation, StockItem
from bemfarma.modules.inventory.services import (
    ReservationDTO,
    ReservationExpiredError,
    ReservationNotActiveError,
    ReservationNotFoundError,
    ReservationRequestLine,
    consume_reservation,
    expire_reservations,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE, RESERVATION_TTL
from bemfarma.modules.inventory.tests.factories import create_batch, stock
from bemfarma.platform.database import atomic
from bemfarma.platform.persistence import utc_now


class ReservationTransition(Protocol):
    def __call__(self, session: Session, *, reservation_id: uuid.UUID) -> ReservationDTO: ...


def reserve_units(session: Session, batch: StockItem, quantity: int) -> ReservationDTO:
    return reserve(
        session,
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(batch.sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    )


def make_overdue(session: Session, reservation_id: uuid.UUID) -> None:
    with atomic(session):
        session.execute(
            update(Reservation)
            .where(Reservation.id == reservation_id)
            .values(expires_at=utc_now() - timedelta(seconds=1))
        )


def status_of(session: Session, reservation_id: uuid.UUID) -> str:
    with atomic(session):
        return session.execute(
            select(Reservation.status).where(Reservation.id == reservation_id)
        ).scalar_one()


def test_release_returns_reserved_units(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(session, batch, 3)

    released = release_reservation(session, reservation_id=reservation.id)

    assert released.status == ReservationStatus.RELEASED
    assert stock(session, batch) == (5, 0)


def test_consume_deducts_on_hand_and_reserved(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(session, batch, 3)

    consumed = consume_reservation(session, reservation_id=reservation.id)

    assert consumed.status == ReservationStatus.CONSUMED
    assert stock(session, batch) == (2, 0)


def test_consume_spanning_batches_deducts_each_allocation(session: Session) -> None:
    sku_id = uuid.uuid4()
    early = create_batch(session, sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=2)
    late = create_batch(session, sku_id=sku_id, expires_at=date(2027, 9, 30), quantity_on_hand=4)
    reservation = reserve_units(session, early, 3)

    consume_reservation(session, reservation_id=reservation.id)

    assert (stock(session, early), stock(session, late)) == ((0, 0), (3, 0))


@pytest.mark.parametrize('first', [release_reservation, consume_reservation])
@pytest.mark.parametrize('second', [release_reservation, consume_reservation])
def test_terminal_reservations_cannot_transition_again(
    session: Session, first: ReservationTransition, second: ReservationTransition
) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(session, batch, 2)
    first(session, reservation_id=reservation.id)
    stock_after_first = stock(session, batch)

    with pytest.raises(ReservationNotActiveError):
        second(session, reservation_id=reservation.id)

    assert stock(session, batch) == stock_after_first


def test_overdue_reservation_cannot_be_consumed_even_before_the_worker_runs(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(session, batch, 2)
    make_overdue(session, reservation.id)

    with pytest.raises(ReservationExpiredError):
        consume_reservation(session, reservation_id=reservation.id)

    assert stock(session, batch) == (5, 2)
    assert status_of(session, reservation.id) == ReservationStatus.ACTIVE


def test_expire_releases_only_overdue_active_reservations(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=10)
    overdue = reserve_units(session, batch, 2)
    current = reserve_units(session, batch, 3)
    already_consumed = reserve_units(session, batch, 1)
    consume_reservation(session, reservation_id=already_consumed.id)
    make_overdue(session, overdue.id)
    make_overdue(session, already_consumed.id)

    assert expire_reservations(session) == 1

    with atomic(session):
        statuses = dict(session.execute(select(Reservation.id, Reservation.status)).all())
    assert statuses == {
        overdue.id: ReservationStatus.EXPIRED,
        current.id: ReservationStatus.ACTIVE,
        already_consumed.id: ReservationStatus.CONSUMED,
    }
    assert stock(session, batch) == (9, 3)
    assert expire_reservations(session) == 0


def test_expire_respects_batch_size(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=10)
    for _ in range(3):
        make_overdue(session, reserve_units(session, batch, 1).id)

    assert expire_reservations(session, batch_size=2) == 2
    assert expire_reservations(session, batch_size=2) == 1
    assert stock(session, batch) == (10, 0)


def test_unknown_reservation_is_reported(session: Session) -> None:
    with pytest.raises(ReservationNotFoundError):
        release_reservation(session, reservation_id=uuid.uuid4())


def test_transitions_are_logged_with_opaque_identifiers(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(session, batch, 1)

    with caplog.at_level('INFO', logger='bemfarma.modules.inventory'):
        release_reservation(session, reservation_id=reservation.id)

    record = next(r for r in caplog.records if r.getMessage() == 'inventory.reservation_transitioned')
    assert (record.__dict__['reservation_id'], record.__dict__['status']) == (
        str(reservation.id),
        ReservationStatus.RELEASED.value,
    )
