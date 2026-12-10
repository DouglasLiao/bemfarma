"""Pure reservation policies: request consolidation and FEFO allocation."""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from bemfarma.modules.inventory.dtos import ReservationRequestLine
from bemfarma.modules.inventory.exceptions import InsufficientStockError, InvalidReservationRequestError


@dataclass(frozen=True, slots=True)
class BatchAvailability:
    stock_item_id: uuid.UUID
    sku_id: uuid.UUID
    available: int


@dataclass(frozen=True, slots=True)
class BatchAllocation:
    stock_item_id: uuid.UUID
    sku_id: uuid.UUID
    quantity: int


def consolidate_quantities(lines: Iterable[ReservationRequestLine]) -> dict[uuid.UUID, int]:
    """Sum quantities per SKU and return them in deterministic lock order (ascending SKU)."""
    totals: dict[uuid.UUID, int] = {}
    for line in lines:
        if line.quantity <= 0:
            raise InvalidReservationRequestError(f'Quantity for SKU {line.sku_id} must be positive.')
        totals[line.sku_id] = totals.get(line.sku_id, 0) + line.quantity
    if not totals:
        raise InvalidReservationRequestError('A reservation needs at least one line.')
    return dict(sorted(totals.items()))


def allocate_fefo(
    sku_id: uuid.UUID, requested: int, batches: Sequence[BatchAvailability]
) -> list[BatchAllocation]:
    """Allocate from batches already ordered by expiry (first expired, first out).

    Raises InsufficientStockError when the batches cannot cover the requested quantity.
    """
    allocations: list[BatchAllocation] = []
    remaining = requested
    for batch in batches:
        if remaining == 0:
            break
        if batch.sku_id != sku_id or batch.available <= 0:
            continue
        quantity = min(batch.available, remaining)
        allocations.append(BatchAllocation(batch.stock_item_id, sku_id, quantity))
        remaining -= quantity
    if remaining > 0:
        available = sum(
            batch.available for batch in batches if batch.sku_id == sku_id and batch.available > 0
        )
        raise InsufficientStockError(sku_id, requested, available)
    return allocations
