"""Synthetic stock fixtures for inventory tests."""

import uuid
from datetime import date

from bemfarma.modules.inventory.models import StockItem


def create_batch(
    *, sku_id: uuid.UUID, expires_at: date, quantity_on_hand: int, batch_code: str | None = None
) -> StockItem:
    return StockItem.objects.create(
        sku_id=sku_id,
        batch_code=batch_code or f'B-{uuid.uuid4().hex[:8]}',
        expires_at=expires_at,
        quantity_on_hand=quantity_on_hand,
    )
