import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.constants import (
    EVENT_RESERVATION_CONSUMED,
    EVENT_RESERVATION_CREATED,
    EVENT_RESERVATION_EXPIRED,
    EVENT_RESERVATION_RELEASED,
)
from bemfarma.modules.inventory.models import Reservation
from bemfarma.modules.inventory.services import (
    InsufficientStockError,
    ReservationRequestLine,
    consume_reservation,
    expire_reservations,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE, RESERVATION_TTL
from bemfarma.modules.inventory.tests.factories import create_batch
from bemfarma.platform.database import atomic
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.persistence import utc_now


def reserve_one(session: Session, quantity: int = 2) -> uuid.UUID:
    batch = create_batch(session, sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    return reserve(
        session,
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(batch.sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
        reservation_ttl=RESERVATION_TTL,
    ).id


def event_types(session: Session, reservation_id: uuid.UUID) -> list[str]:
    with atomic(session):
        return list(
            session.scalars(
                select(OutboxEvent.event_type)
                .where(OutboxEvent.aggregate_id == reservation_id)
                .order_by(OutboxEvent.id)
            )
        )


def test_reserve_records_a_versioned_created_event_with_allocations(session: Session) -> None:
    reservation_id = reserve_one(session)

    with atomic(session):
        event = session.scalars(select(OutboxEvent).where(OutboxEvent.aggregate_id == reservation_id)).one()
    assert (event.event_type, event.version) == (EVENT_RESERVATION_CREATED, 1)
    assert event.payload['reservation_id'] == str(reservation_id)
    allocations = event.payload['allocations']
    assert isinstance(allocations, list)
    assert [line['quantity'] for line in allocations if isinstance(line, dict)] == [2]


def test_each_transition_records_its_event(session: Session) -> None:
    released, consumed, expired = reserve_one(session), reserve_one(session), reserve_one(session)
    release_reservation(session, reservation_id=released)
    consume_reservation(session, reservation_id=consumed)
    with atomic(session):
        session.execute(
            update(Reservation)
            .where(Reservation.id == expired)
            .values(expires_at=utc_now() - timedelta(seconds=1))
        )
    expire_reservations(session)

    assert event_types(session, released) == [EVENT_RESERVATION_CREATED, EVENT_RESERVATION_RELEASED]
    assert event_types(session, consumed) == [EVENT_RESERVATION_CREATED, EVENT_RESERVATION_CONSUMED]
    assert event_types(session, expired) == [EVENT_RESERVATION_CREATED, EVENT_RESERVATION_EXPIRED]


def test_a_rejected_reservation_records_no_event(session: Session) -> None:
    with pytest.raises(InsufficientStockError):
        reserve_one(session, quantity=6)

    with atomic(session):
        assert session.scalar(select(func.count()).select_from(OutboxEvent)) == 0
