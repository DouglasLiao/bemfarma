"""Immutable data transfer objects exposed by the inventory public API."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class ReservationRequestLine:
    sku_id: uuid.UUID
    quantity: int


@dataclass(frozen=True, slots=True)
class AllocationDTO:
    stock_item_id: uuid.UUID
    sku_id: uuid.UUID
    quantity: int


@dataclass(frozen=True, slots=True)
class ReservationDTO:
    id: uuid.UUID
    order_id: uuid.UUID
    status: str
    expires_at: datetime
    allocations: tuple[AllocationDTO, ...]


@dataclass(frozen=True, slots=True)
class StockReceiptInput:
    """A batch received by the owner. A known `(sku_id, batch_code)` adds to that batch."""

    sku_id: uuid.UUID
    batch_code: str
    expires_at: date
    quantity: int
    actor_id: uuid.UUID
    idempotency_key: uuid.UUID
    note: str = ''


@dataclass(frozen=True, slots=True)
class StockAdjustmentInput:
    """A signed correction of one batch's on-hand quantity (loss, damage, count)."""

    stock_item_id: uuid.UUID
    quantity_delta: int
    reason: str
    actor_id: uuid.UUID
    idempotency_key: uuid.UUID
    note: str = ''


@dataclass(frozen=True, slots=True)
class StockMovementDTO:
    id: uuid.UUID
    stock_item_id: uuid.UUID
    sku_id: uuid.UUID
    kind: str
    quantity_delta: int
    reason: str | None
    note: str
    actor_id: uuid.UUID | None
    reference_id: uuid.UUID | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class StockBatchDTO:
    id: uuid.UUID
    sku_id: uuid.UUID
    batch_code: str
    expires_at: date
    quantity_on_hand: int
    quantity_reserved: int


@dataclass(frozen=True, slots=True)
class StockBatchPage:
    items: tuple[StockBatchDTO, ...]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class SkuAvailabilityDTO:
    """Units available to sell for one SKU, excluding batches that expire within the delivery window."""

    sku_id: uuid.UUID
    minimum_expiry_date: date
    available: int
