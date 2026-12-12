"""Domain events of the inventory context (contract version 1)."""

import uuid
from collections.abc import Sequence

from bemfarma.modules.inventory.constants import (
    EVENT_RESERVATION_CONSUMED,
    EVENT_RESERVATION_CREATED,
    EVENT_RESERVATION_EXPIRED,
    EVENT_RESERVATION_RELEASED,
    EVENT_STOCK_ADJUSTED,
    EVENT_STOCK_RECEIVED,
    EVENT_VERSION,
    ReservationStatus,
    StockMovementKind,
)
from bemfarma.modules.inventory.dtos import AllocationDTO, StockMovementDTO
from bemfarma.platform.messaging.contracts import DomainEvent, JsonValue

EVENT_TYPE_BY_STATUS = {
    ReservationStatus.ACTIVE: EVENT_RESERVATION_CREATED,
    ReservationStatus.RELEASED: EVENT_RESERVATION_RELEASED,
    ReservationStatus.CONSUMED: EVENT_RESERVATION_CONSUMED,
    ReservationStatus.EXPIRED: EVENT_RESERVATION_EXPIRED,
}

# Owner-operated movements publish events; consumption and returns travel with their reservation.
EVENT_TYPE_BY_MOVEMENT_KIND = {
    StockMovementKind.RECEIPT: EVENT_STOCK_RECEIVED,
    StockMovementKind.ADJUSTMENT: EVENT_STOCK_ADJUSTED,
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


def stock_movement_event(movement: StockMovementDTO) -> DomainEvent:
    """`inventory.stock_received` or `inventory.stock_adjusted`, recorded with the movement."""
    return DomainEvent(
        event_type=EVENT_TYPE_BY_MOVEMENT_KIND[StockMovementKind(movement.kind)],
        version=EVENT_VERSION,
        aggregate_id=movement.stock_item_id,
        payload={
            'movement_id': str(movement.id),
            'stock_item_id': str(movement.stock_item_id),
            'sku_id': str(movement.sku_id),
            'kind': movement.kind,
            'quantity_delta': movement.quantity_delta,
            'reason': movement.reason,
        },
    )
