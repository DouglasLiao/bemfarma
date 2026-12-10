"""State-changing command handlers of the inventory context (lightweight CQRS).

Lock protocol shared by every command that touches reserved stock:

1. Lock the reservation row (`select_for_update`) when the command acts on an existing reservation.
2. Lock the affected batches in one query ordered by `(sku_id, expires_at, id)`.

`reserve` creates its reservation only after locking batches and never locks an existing
reservation, so no command waits for a reservation while holding batch locks.
"""

import logging
import uuid
from collections.abc import Sequence
from datetime import date, datetime

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from bemfarma.modules.inventory.constants import DEFAULT_EXPIRATION_BATCH_SIZE
from bemfarma.modules.inventory.dtos import AllocationDTO, ReservationDTO, ReservationRequestLine
from bemfarma.modules.inventory.events import reservation_event
from bemfarma.modules.inventory.exceptions import (
    ConcurrentStockChangeError,
    InsufficientStockError,
    ReservationExpiredError,
    ReservationNotActiveError,
    ReservationNotFoundError,
)
from bemfarma.modules.inventory.models import (
    Reservation,
    ReservationAllocation,
    ReservationStatus,
    StockItem,
)
from bemfarma.modules.inventory.policies import (
    BatchAllocation,
    BatchAvailability,
    allocate_fefo,
    consolidate_quantities,
)
from bemfarma.platform.messaging.outbox import record_event

logger = logging.getLogger(__name__)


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
            try:
                allocations.extend(allocate_fefo(sku_id, requested, availability))
            except InsufficientStockError as shortage:
                logger.info(
                    'inventory.reservation_rejected',
                    extra={
                        'order_id': str(order_id),
                        'sku_id': str(shortage.sku_id),
                        'requested': shortage.requested,
                        'available': shortage.available,
                    },
                )
                raise

        for allocation in allocations:
            updated_rows = StockItem.objects.filter(
                id=allocation.stock_item_id,
                expires_at__gt=minimum_expiry_date,
                quantity_on_hand__gte=F('quantity_reserved') + allocation.quantity,
            ).update(quantity_reserved=F('quantity_reserved') + allocation.quantity, updated_at=now)
            if updated_rows != 1:
                raise _guard_failed('reservation', allocation.stock_item_id)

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
        allocation_dtos = tuple(
            AllocationDTO(allocation.stock_item_id, allocation.sku_id, allocation.quantity)
            for allocation in allocations
        )
        record_event(
            reservation_event(
                reservation_id=reservation.id,
                order_id=order_id,
                status=ReservationStatus.ACTIVE,
                allocations=allocation_dtos,
            )
        )

    logger.info(
        'inventory.reservation_created',
        extra={
            'reservation_id': str(reservation.id),
            'order_id': str(order_id),
            'allocation_count': len(allocations),
        },
    )
    return ReservationDTO(
        id=reservation.id,
        order_id=reservation.order_id,
        status=reservation.status,
        expires_at=reservation.expires_at,
        allocations=allocation_dtos,
    )


def release_reservation(*, reservation_id: uuid.UUID) -> ReservationDTO:
    """Return the reserved quantities to their batches (for example, order cancellation)."""
    with transaction.atomic():
        reservation = _lock_active_reservation(reservation_id)
        allocations = _lock_allocated_batches(reservation)
        _return_reserved_stock(allocations, timezone.now())
        return _finish(reservation, allocations, ReservationStatus.RELEASED)


def consume_reservation(*, reservation_id: uuid.UUID) -> ReservationDTO:
    """Turn the reservation into a sale after provider-confirmed payment.

    Physically deducts stock: `quantity_on_hand` and `quantity_reserved` both decrease by the
    allocated quantity (proposed default in ADR 0010). An elapsed TTL is checked here as well,
    so consumption never depends on the expiration worker running on time.
    """
    with transaction.atomic():
        reservation = _lock_active_reservation(reservation_id)
        now = timezone.now()
        if reservation.expires_at <= now:
            logger.info(
                'inventory.reservation_consume_rejected_expired',
                extra={'reservation_id': str(reservation_id)},
            )
            raise ReservationExpiredError(reservation_id)
        allocations = _lock_allocated_batches(reservation)
        for allocation in allocations:
            updated_rows = StockItem.objects.filter(
                id=allocation.stock_item_id,
                quantity_reserved__gte=allocation.quantity,
                quantity_on_hand__gte=allocation.quantity,
            ).update(
                quantity_on_hand=F('quantity_on_hand') - allocation.quantity,
                quantity_reserved=F('quantity_reserved') - allocation.quantity,
                updated_at=now,
            )
            if updated_rows != 1:
                raise _guard_failed('consumption', allocation.stock_item_id)
        return _finish(reservation, allocations, ReservationStatus.CONSUMED)


def expire_reservations(
    *, now: datetime | None = None, batch_size: int = DEFAULT_EXPIRATION_BATCH_SIZE
) -> int:
    """Expire up to `batch_size` active reservations whose TTL elapsed; return how many.

    Each reservation is claimed and released in its own short transaction. `skip_locked` lets
    concurrent workers share the backlog and skip reservations that a consume or release
    command is handling right now; that command re-checks state after acquiring the lock.
    """
    cutoff = now or timezone.now()
    expired = 0
    for _ in range(batch_size):
        with transaction.atomic():
            reservation = (
                Reservation.objects.select_for_update(skip_locked=True)
                .filter(status=ReservationStatus.ACTIVE, expires_at__lte=cutoff)
                .order_by('expires_at', 'id')
                .first()
            )
            if reservation is None:
                break
            allocations = _lock_allocated_batches(reservation)
            _return_reserved_stock(allocations, cutoff)
            _finish(reservation, allocations, ReservationStatus.EXPIRED)
        expired += 1
    if expired:
        logger.info('inventory.reservations_expired', extra={'expired_count': expired})
    return expired


def _lock_active_reservation(reservation_id: uuid.UUID) -> Reservation:
    reservation = Reservation.objects.select_for_update().filter(id=reservation_id).first()
    if reservation is None:
        raise ReservationNotFoundError(reservation_id)
    if reservation.status != ReservationStatus.ACTIVE:
        raise ReservationNotActiveError(reservation_id, reservation.status)
    return reservation


def _lock_allocated_batches(reservation: Reservation) -> list[ReservationAllocation]:
    allocations = list(ReservationAllocation.objects.filter(reservation=reservation).order_by('id'))
    list(
        StockItem.objects.select_for_update()
        .filter(id__in=[allocation.stock_item_id for allocation in allocations])
        .order_by('sku_id', 'expires_at', 'id')
    )
    return allocations


def _return_reserved_stock(allocations: Sequence[ReservationAllocation], now: datetime) -> None:
    for allocation in allocations:
        updated_rows = StockItem.objects.filter(
            id=allocation.stock_item_id, quantity_reserved__gte=allocation.quantity
        ).update(quantity_reserved=F('quantity_reserved') - allocation.quantity, updated_at=now)
        if updated_rows != 1:
            raise _guard_failed('release', allocation.stock_item_id)


def _guard_failed(operation: str, stock_item_id: uuid.UUID) -> ConcurrentStockChangeError:
    logger.error(
        'inventory.guarded_update_failed',
        extra={'operation': operation, 'stock_item_id': str(stock_item_id)},
    )
    return ConcurrentStockChangeError(f'Guarded {operation} update failed for stock item {stock_item_id}.')


def _finish(
    reservation: Reservation, allocations: Sequence[ReservationAllocation], status: ReservationStatus
) -> ReservationDTO:
    """Apply the terminal transition and record its event; runs inside the caller's transaction."""
    updated_rows = Reservation.objects.filter(id=reservation.id, status=ReservationStatus.ACTIVE).update(
        status=status, updated_at=timezone.now()
    )
    if updated_rows != 1:
        raise ReservationNotActiveError(reservation.id, reservation.status)
    allocation_dtos = tuple(
        AllocationDTO(allocation.stock_item_id, allocation.sku_id, allocation.quantity)
        for allocation in allocations
    )
    record_event(
        reservation_event(
            reservation_id=reservation.id,
            order_id=reservation.order_id,
            status=status,
            allocations=allocation_dtos,
        )
    )
    logger.info(
        'inventory.reservation_transitioned',
        extra={
            'reservation_id': str(reservation.id),
            'order_id': str(reservation.order_id),
            'status': status.value,
        },
    )
    return ReservationDTO(
        id=reservation.id,
        order_id=reservation.order_id,
        status=status,
        expires_at=reservation.expires_at,
        allocations=allocation_dtos,
    )
