"""Contracts that the inventory HTTP adapter depends on (dependency inversion)."""

import uuid
from datetime import date
from typing import Protocol

from bemfarma.modules.inventory.dtos import (
    SkuAvailabilityDTO,
    StockAdjustmentInput,
    StockBatchPage,
    StockMovementDTO,
    StockReceiptInput,
)


class InventoryStaffService(Protocol):
    """Owner-operated stock commands and queries (Phase 1)."""

    def receive_stock(self, *, receipt: StockReceiptInput) -> StockMovementDTO: ...

    def adjust_stock(self, *, adjustment: StockAdjustmentInput) -> StockMovementDTO: ...

    def list_batches(self, *, sku_id: uuid.UUID | None, limit: int, offset: int) -> StockBatchPage: ...

    def get_sku_availability(self, *, sku_id: uuid.UUID, delivery_date: date) -> SkuAvailabilityDTO: ...

    def is_active_staff(self, *, user_id: uuid.UUID) -> bool: ...
