import uuid
from datetime import date, timedelta

import pytest
from django.utils import timezone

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
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE
from bemfarma.modules.inventory.tests.factories import create_batch
from bemfarma.platform.messaging.models import OutboxEvent

pytestmark = pytest.mark.django_db


def reserve_one(quantity: int = 2) -> uuid.UUID:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    return reserve(
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(batch.sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
    ).id


def event_types(reservation_id: uuid.UUID) -> list[str]:
    return list(
        OutboxEvent.objects.filter(aggregate_id=reservation_id)
        .order_by('id')
        .values_list('event_type', flat=True)
    )


def test_reserve_records_a_versioned_created_event_with_allocations() -> None:
    reservation_id = reserve_one()

    event = OutboxEvent.objects.get(aggregate_id=reservation_id)
    assert (event.event_type, event.version) == (EVENT_RESERVATION_CREATED, 1)
    assert event.payload['reservation_id'] == str(reservation_id)
    assert [line['quantity'] for line in event.payload['allocations']] == [2]


def test_each_transition_records_its_event() -> None:
    released, consumed, expired = reserve_one(), reserve_one(), reserve_one()
    release_reservation(reservation_id=released)
    consume_reservation(reservation_id=consumed)
    Reservation.objects.filter(id=expired).update(expires_at=timezone.now() - timedelta(seconds=1))
    expire_reservations()

    assert event_types(released) == [EVENT_RESERVATION_CREATED, EVENT_RESERVATION_RELEASED]
    assert event_types(consumed) == [EVENT_RESERVATION_CREATED, EVENT_RESERVATION_CONSUMED]
    assert event_types(expired) == [EVENT_RESERVATION_CREATED, EVENT_RESERVATION_EXPIRED]


def test_a_rejected_reservation_records_no_event() -> None:
    with pytest.raises(InsufficientStockError):
        reserve_one(quantity=6)

    assert not OutboxEvent.objects.exists()
