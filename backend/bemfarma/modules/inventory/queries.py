"""Side-effect-free query handlers of the inventory context, returning DTOs."""

import uuid
from datetime import date

from django.db.models import F, Sum

from bemfarma.modules.inventory.models import StockItem


def get_available_quantity(*, sku_id: uuid.UUID, minimum_expiry_date: date) -> int:
    """Return on-hand minus reserved units over batches expiring after `minimum_expiry_date`.

    Informational only: checkout must reserve through `reserve`, which re-checks under locks.
    """
    result = StockItem.objects.filter(sku_id=sku_id, expires_at__gt=minimum_expiry_date).aggregate(
        available=Sum(F('quantity_on_hand') - F('quantity_reserved'))
    )
    available = result['available']
    return int(available) if available is not None else 0
