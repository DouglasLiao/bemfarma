"""Synthetic stock fixtures for inventory tests."""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.models import StockItem
from bemfarma.platform.database import atomic


def create_batch(
    session: Session,
    *,
    sku_id: uuid.UUID,
    expires_at: date,
    quantity_on_hand: int,
    batch_code: str | None = None,
) -> StockItem:
    batch = StockItem(
        id=uuid.uuid4(),
        sku_id=sku_id,
        batch_code=batch_code or f'B-{uuid.uuid4().hex[:8]}',
        expires_at=expires_at,
        quantity_on_hand=quantity_on_hand,
        quantity_reserved=0,
    )
    with atomic(session):
        session.add(batch)
    return batch


def stock(session: Session, batch: StockItem) -> tuple[int, int]:
    """Current (on hand, reserved) of `batch`, read again from the database."""
    with atomic(session):
        on_hand, reserved = session.execute(
            select(StockItem.quantity_on_hand, StockItem.quantity_reserved).where(StockItem.id == batch.id)
        ).one()
    return on_hand, reserved
