"""Wiring: concrete implementations behind the inventory interfaces."""

import uuid
from datetime import date

from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import is_active_staff
from bemfarma.modules.inventory import commands, queries
from bemfarma.modules.inventory.dtos import (
    SkuAvailabilityDTO,
    StockAdjustmentInput,
    StockBatchPage,
    StockMovementDTO,
    StockReceiptInput,
)
from bemfarma.modules.inventory.interfaces import InventoryStaffService


class OrmInventoryStaffService:
    """Inventory staff operations backed by the context's own PostgreSQL schema."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def receive_stock(self, *, receipt: StockReceiptInput) -> StockMovementDTO:
        return commands.receive_stock(self.session, receipt=receipt)

    def adjust_stock(self, *, adjustment: StockAdjustmentInput) -> StockMovementDTO:
        return commands.adjust_stock(self.session, adjustment=adjustment)

    def list_batches(self, *, sku_id: uuid.UUID | None, limit: int, offset: int) -> StockBatchPage:
        return queries.list_batches(self.session, sku_id=sku_id, limit=limit, offset=offset)

    def get_sku_availability(self, *, sku_id: uuid.UUID, delivery_date: date) -> SkuAvailabilityDTO:
        return queries.get_sku_availability(self.session, sku_id=sku_id, delivery_date=delivery_date)

    def is_active_staff(self, *, user_id: uuid.UUID) -> bool:
        return is_active_staff(self.session, user_id=user_id)


def get_inventory_staff_service(session: Session) -> InventoryStaffService:
    return OrmInventoryStaffService(session)
