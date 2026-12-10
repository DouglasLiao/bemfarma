"""Domain events of the inventory context (contract version 1)."""

import uuid
from collections.abc import Sequence

from bemfarma.modules.inventory.constants import (
    EVENT_RESERVATION_CONSUMED,
    EVENT_RESERVATION_CREATED,
    EVENT_RESERVATION_EXPIRED,
    EVENT_RESERVATION_RELEASED,
    EVENT_VERSION,
)
from bemfarma.modules.inventory.dtos import AllocationDTO
from bemfarma.modules.inventory.models import ReservationStatus
from bemfarma.platform.messaging.contracts import DomainEvent, JsonValue

EVENT_TYPE_BY_STATUS = {
    ReservationStatus.ACTIVE: EVENT_RESERVATION_CREATED,
    ReservationStatus.RELEASED: EVENT_RESERVATION_RELEASED,
    ReservationStatus.CONSUMED: EVENT_RESERVATION_CONSUMED,
    ReservationStatus.EXPIRED: EVENT_RESERVATION_EXPIRED,
}


def reservation_event(
    *,
    reservation_id: uuid.UUID,
    order_id: uuid.UUID,
    status: ReservationStatus,
    allocations: Sequence[AllocationDTO],
) -> DomainEvent:
    lines: list[JsonValue] = [
        {
            'stock_item_id': str(allocation.stock_item_id),
            'sku_id': str(allocation.sku_id),
            'quantity': allocation.quantity,
        }
        for allocation in allocations
    ]
    return DomainEvent(
        event_type=EVENT_TYPE_BY_STATUS[status],
        version=EVENT_VERSION,
        aggregate_id=reservation_id,
        payload={
            'reservation_id': str(reservation_id),
            'order_id': str(order_id),
            'status': status.value,
            'allocations': lines,
        },
    )
