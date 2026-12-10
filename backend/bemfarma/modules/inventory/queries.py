"""Side-effect-free query handlers of the inventory context, returning DTOs."""

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
