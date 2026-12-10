"""Immutable data transfer objects exposed by the inventory public API."""

import uuid
from dataclasses import dataclass
from datetime import datetime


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
