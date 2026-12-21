"""Side-effect-free query handlers of the inventory context, returning DTOs."""

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.dtos import SkuAvailabilityDTO, StockBatchPage, StockMovementDTO
from bemfarma.modules.inventory.models import StockItem
from bemfarma.platform.database import atomic


def get_available_quantity(session: Session, *, sku_id: uuid.UUID, minimum_expiry_date: date) -> int:
    """Return on-hand minus reserved units over batches expiring after `minimum_expiry_date`.

    Informational only: checkout must reserve through `reserve`, which re-checks under locks.
    """
    with atomic(session):
        available = session.execute(
            select(func.sum(StockItem.quantity_on_hand - StockItem.quantity_reserved)).where(
                StockItem.sku_id == sku_id, StockItem.expires_at > minimum_expiry_date
            )
        ).scalar_one_or_none()
    return int(available) if available is not None else 0


def list_batches(session: Session, *, sku_id: uuid.UUID | None, limit: int, offset: int) -> StockBatchPage:
    """Batches ordered by `(sku_id, expires_at, id)`, optionally for one SKU (staff listing).

    Phase 1 skeleton.
    """
    raise NotImplementedError('inventory.list_batches is part of the Phase 1 skeleton.')


def get_sku_availability(session: Session, *, sku_id: uuid.UUID, delivery_date: date) -> SkuAvailabilityDTO:
    """Units available for one SKU, excluding batches that expire by `delivery_date` plus the margin.

    Phase 1 skeleton. The expiry margin beyond delivery is still a proposal (ADR 0010, initially
    zero days); this query applies it once decided.
    """
    raise NotImplementedError('inventory.get_sku_availability is part of the Phase 1 skeleton.')


def list_movements(session: Session, *, stock_item_id: uuid.UUID) -> tuple[StockMovementDTO, ...]:
    """Audit trail of one batch, newest first.

    Phase 1 skeleton.
    """
    raise NotImplementedError('inventory.list_movements is part of the Phase 1 skeleton.')
