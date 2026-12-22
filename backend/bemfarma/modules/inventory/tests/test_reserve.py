import uuid
from datetime import date

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.constants import ReservationStatus
from bemfarma.modules.inventory.models import Reservation, StockItem
from bemfarma.modules.inventory.services import (
    InsufficientStockError,
    InvalidReservationRequestError,
    ReservationRequestLine,
    get_available_quantity,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE, RESERVATION_TTL
from bemfarma.modules.inventory.tests.factories import create_batch, stock
from bemfarma.platform.database import atomic
from bemfarma.platform.persistence import utc_now


def reserve_lines(session: Session, lines: list[ReservationRequestLine]) -> None:
    reserve(
        session,
        order_id=uuid.uuid4(),
        lines=lines,
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    )


def test_reserve_allocates_fefo_across_batches(session: Session) -> None:
    sku_id = uuid.uuid4()
    late = create_batch(session, sku_id=sku_id, expires_at=date(2027, 12, 31), quantity_on_hand=10)
    early = create_batch(session, sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=3)

    reservation = reserve(
        session,
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(sku_id, 5)],
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    )

    assert reservation.status == ReservationStatus.ACTIVE
    assert [(a.stock_item_id, a.quantity) for a in reservation.allocations] == [(early.id, 3), (late.id, 2)]
    assert (stock(session, early)[1], stock(session, late)[1]) == (3, 2)
    assert get_available_quantity(session, sku_id=sku_id, minimum_expiry_date=DELIVERY_DATE) == 8


def test_reserve_ignores_batches_expiring_within_delivery_window(session: Session) -> None:
    sku_id = uuid.uuid4()
    create_batch(session, sku_id=sku_id, expires_at=DELIVERY_DATE, quantity_on_hand=10)
    eligible = create_batch(session, sku_id=sku_id, expires_at=date(2027, 6, 30), quantity_on_hand=1)

    reservation = reserve(
        session,
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(sku_id, 1)],
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    )

    assert [a.stock_item_id for a in reservation.allocations] == [eligible.id]
    with pytest.raises(InsufficientStockError):
        reserve_lines(session, [ReservationRequestLine(sku_id, 1)])


def test_shortage_in_one_line_rolls_back_every_allocation(session: Session) -> None:
    available_sku, scarce_sku = uuid.uuid4(), uuid.uuid4()
    available = create_batch(session, sku_id=available_sku, expires_at=date(2027, 6, 30), quantity_on_hand=5)
    create_batch(session, sku_id=scarce_sku, expires_at=date(2027, 6, 30), quantity_on_hand=1)

    with pytest.raises(InsufficientStockError) as raised:
        reserve_lines(
            session, [ReservationRequestLine(available_sku, 2), ReservationRequestLine(scarce_sku, 2)]
        )

    assert raised.value.sku_id == scarce_sku
    assert stock(session, available)[1] == 0
    with atomic(session):
        assert session.scalar(select(func.count()).select_from(Reservation)) == 0


def test_database_rejects_reserving_more_than_on_hand(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=1)

    with pytest.raises(IntegrityError), atomic(session):
        session.execute(update(StockItem).where(StockItem.id == batch.id).values(quantity_reserved=2))


def reserve_for_order(session: Session, order_id: uuid.UUID, sku_id: uuid.UUID, quantity: int) -> uuid.UUID:
    return reserve(
        session,
        order_id=order_id,
        lines=[ReservationRequestLine(sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    ).id


def test_second_active_reservation_for_one_order_is_rejected_without_reserving(session: Session) -> None:
    order_id = uuid.uuid4()
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reserve_for_order(session, order_id, batch.sku_id, 2)

    with pytest.raises(InvalidReservationRequestError):
        reserve_for_order(session, order_id, batch.sku_id, 2)

    assert stock(session, batch)[1] == 2
    with atomic(session):
        assert session.scalar(select(func.count()).select_from(Reservation)) == 1


def test_an_order_may_reserve_again_after_its_reservation_ends(session: Session) -> None:
    order_id = uuid.uuid4()
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    first = reserve_for_order(session, order_id, batch.sku_id, 2)
    release_reservation(session, reservation_id=first)

    second = reserve_for_order(session, order_id, batch.sku_id, 3)

    assert second != first
    assert stock(session, batch)[1] == 3


def test_database_rejects_a_second_active_reservation_for_one_order(session: Session) -> None:
    order_id = uuid.uuid4()
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reserve_for_order(session, order_id, batch.sku_id, 1)

    with pytest.raises(IntegrityError), atomic(session):
        session.add(
            Reservation(
                id=uuid.uuid4(),
                order_id=order_id,
                status=ReservationStatus.ACTIVE,
                expires_at=utc_now() + RESERVATION_TTL,
            )
        )
        session.flush()


def test_database_rejects_an_unknown_reservation_status(session: Session) -> None:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=1)
    reservation_id = reserve_for_order(session, uuid.uuid4(), batch.sku_id, 1)

    with pytest.raises(IntegrityError), atomic(session):
        session.execute(update(Reservation).where(Reservation.id == reservation_id).values(status='PAID'))
