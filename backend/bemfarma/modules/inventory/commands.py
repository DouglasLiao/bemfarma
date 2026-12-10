"""State-changing command handlers of the inventory context (lightweight CQRS)."""

import uuid
from collections.abc import Sequence
from datetime import date

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from bemfarma.modules.inventory.dtos import AllocationDTO, ReservationDTO, ReservationRequestLine
from bemfarma.modules.inventory.errors import ConcurrentStockChangeError
from bemfarma.modules.inventory.models import Reservation, ReservationAllocation, StockItem
from bemfarma.modules.inventory.policies import (
    BatchAllocation,
    BatchAvailability,
    allocate_fefo,
    consolidate_quantities,
)


def reserve(
    *, order_id: uuid.UUID, lines: Sequence[ReservationRequestLine], minimum_expiry_date: date
) -> ReservationDTO:
    """Reserve every requested line from eligible batches using FEFO, or nothing at all.

    Participates in the caller's transaction (for example, checkout). Eligible batches expire
    strictly after `minimum_expiry_date`. Batches are locked in one deterministic order,
    `(sku_id, expires_at, id)`, before availability is computed; a guarded conditional update
    protects each increment as well. A shortage in any line rolls back all allocations.
    """
    quantities = consolidate_quantities(lines)
    now = timezone.now()

    with transaction.atomic():
        locked_batches = list(
            StockItem.objects.select_for_update()
            .filter(sku_id__in=list(quantities), expires_at__gt=minimum_expiry_date)
            .order_by('sku_id', 'expires_at', 'id')
        )

        allocations: list[BatchAllocation] = []
        for sku_id, requested in quantities.items():
            availability = [
                BatchAvailability(batch.id, batch.sku_id, batch.quantity_on_hand - batch.quantity_reserved)
                for batch in locked_batches
                if batch.sku_id == sku_id
            ]
            allocations.extend(allocate_fefo(sku_id, requested, availability))

        for allocation in allocations:
            updated_rows = StockItem.objects.filter(
                id=allocation.stock_item_id,
                expires_at__gt=minimum_expiry_date,
                quantity_on_hand__gte=F('quantity_reserved') + allocation.quantity,
            ).update(quantity_reserved=F('quantity_reserved') + allocation.quantity, updated_at=now)
            if updated_rows != 1:
                raise ConcurrentStockChangeError(
                    f'Guarded reservation update failed for stock item {allocation.stock_item_id}.'
                )

        reservation = Reservation.objects.create(
            order_id=order_id, expires_at=now + settings.INVENTORY_RESERVATION_TTL
        )
        ReservationAllocation.objects.bulk_create(
            ReservationAllocation(
                reservation=reservation,
                stock_item_id=allocation.stock_item_id,
                sku_id=allocation.sku_id,
                quantity=allocation.quantity,
            )
            for allocation in allocations
        )

    return ReservationDTO(
        id=reservation.id,
        order_id=reservation.order_id,
        status=reservation.status,
        expires_at=reservation.expires_at,
        allocations=tuple(
            AllocationDTO(allocation.stock_item_id, allocation.sku_id, allocation.quantity)
            for allocation in allocations
        ),
    )
