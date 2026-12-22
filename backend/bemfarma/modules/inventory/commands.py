"""State-changing command handlers of the inventory context (lightweight CQRS).

Lock protocol shared by every command that touches reserved stock:

1. Lock the reservation row (`FOR UPDATE`) when the command acts on an existing reservation.
2. Lock the affected batches in one query ordered by `(sku_id, expires_at, id)`.

`reserve` creates its reservation only after locking batches and never locks an existing
reservation, so no command waits for a reservation while holding batch locks.

Every command runs in `atomic(session)`: its own transaction, or a savepoint inside the caller's.
"""

import logging
import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.constants import (
    DEFAULT_EXPIRATION_BATCH_SIZE,
    ReservationStatus,
    StockMovementKind,
)
from bemfarma.modules.inventory.dtos import (
    AllocationDTO,
    ReservationDTO,
    ReservationRequestLine,
    StockAdjustmentInput,
    StockMovementDTO,
    StockReceiptInput,
)
from bemfarma.modules.inventory.events import reservation_event
from bemfarma.modules.inventory.exceptions import (
    ConcurrentStockChangeError,
    InsufficientStockError,
    InvalidReservationRequestError,
    InventoryError,
    ReservationExpiredError,
    ReservationNotActiveError,
    ReservationNotFoundError,
)
from bemfarma.modules.inventory.models import Reservation, ReservationAllocation, StockItem, StockMovement
from bemfarma.modules.inventory.policies import (
    BatchAllocation,
    BatchAvailability,
    allocate_fefo,
    consolidate_quantities,
)
from bemfarma.platform.database import affected_rows, atomic
from bemfarma.platform.messaging.outbox import record_event
from bemfarma.platform.persistence import utc_now

logger = logging.getLogger(__name__)


def reserve(
    session: Session,
    *,
    order_id: uuid.UUID,
    lines: Sequence[ReservationRequestLine],
    minimum_expiry_date: date,
    reservation_ttl: timedelta,
) -> ReservationDTO:
    """Reserve every requested line from eligible batches using FEFO, or nothing at all.

    Participates in the caller's transaction (for example, checkout). Eligible batches expire
    strictly after `minimum_expiry_date`. Batches are locked in one deterministic order,
    `(sku_id, expires_at, id)`, before availability is computed; a guarded conditional update
    protects each increment as well. A shortage in any line rolls back all allocations.

    An order holds at most one ACTIVE reservation (a partial unique index enforces it). A second
    call while one is active is a coordination error, not a retry: ordering replays its persisted
    checkout response instead (handoff section 5), so this raises `InvalidReservationRequestError`
    rather than returning a reservation whose lines may differ.
    """
    quantities = consolidate_quantities(lines)
    now = utc_now()

    with atomic(session):
        if _has_active_reservation(session, order_id):
            raise _duplicate_active_reservation(order_id)
        locked_batches = list(
            session.scalars(
                select(StockItem)
                .where(StockItem.sku_id.in_(list(quantities)), StockItem.expires_at > minimum_expiry_date)
                .order_by(StockItem.sku_id, StockItem.expires_at, StockItem.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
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
            updated_rows = affected_rows(
                session.execute(
                    update(StockItem)
                    .where(
                        StockItem.id == allocation.stock_item_id,
                        StockItem.expires_at > minimum_expiry_date,
                        StockItem.quantity_on_hand >= StockItem.quantity_reserved + allocation.quantity,
                    )
                    .values(
                        quantity_reserved=StockItem.quantity_reserved + allocation.quantity, updated_at=now
                    )
                    .execution_options(synchronize_session=False)
                )
            )
            if updated_rows != 1:
                raise _guard_failed('reservation', allocation.stock_item_id)

        reservation = Reservation(
            id=uuid.uuid4(),
            order_id=order_id,
            status=ReservationStatus.ACTIVE,
            expires_at=now + reservation_ttl,
            created_at=now,
            updated_at=now,
        )
        try:
            with atomic(session):
                session.add(reservation)
                session.flush()
        except IntegrityError as error:
            # A concurrent reserve for the same order committed first.
            if not _has_active_reservation(session, order_id):
                raise
            raise _duplicate_active_reservation(order_id) from error
        session.add_all(
            ReservationAllocation(
                id=uuid.uuid4(),
                reservation_id=reservation.id,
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
            session,
            reservation_event(
                reservation_id=reservation.id,
                order_id=order_id,
                status=ReservationStatus.ACTIVE,
                allocations=allocation_dtos,
            ),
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


def release_reservation(session: Session, *, reservation_id: uuid.UUID) -> ReservationDTO:
    """Return the reserved quantities to their batches (for example, order cancellation)."""
    with atomic(session):
        reservation = _lock_active_reservation(session, reservation_id)
        allocations = _lock_allocated_batches(session, reservation)
        _return_reserved_stock(session, allocations, utc_now())
        return _finish(session, reservation, allocations, ReservationStatus.RELEASED)


def consume_reservation(session: Session, *, reservation_id: uuid.UUID) -> ReservationDTO:
    """Turn the reservation into a sale after provider-confirmed payment.

    Physically deducts stock: `quantity_on_hand` and `quantity_reserved` both decrease by the
    allocated quantity (proposed default in ADR 0010), and each batch records one CONSUMPTION
    movement referencing the reservation. An elapsed TTL is checked here as well, so consumption
    never depends on the expiration worker running on time.
    """
    with atomic(session):
        reservation = _lock_active_reservation(session, reservation_id)
        now = utc_now()
        if reservation.expires_at <= now:
            logger.info(
                'inventory.reservation_consume_rejected_expired',
                extra={'reservation_id': str(reservation_id)},
            )
            raise ReservationExpiredError(reservation_id)
        allocations = _lock_allocated_batches(session, reservation)
        for allocation in allocations:
            updated_rows = affected_rows(
                session.execute(
                    update(StockItem)
                    .where(
                        StockItem.id == allocation.stock_item_id,
                        StockItem.quantity_reserved >= allocation.quantity,
                        StockItem.quantity_on_hand >= allocation.quantity,
                    )
                    .values(
                        quantity_on_hand=StockItem.quantity_on_hand - allocation.quantity,
                        quantity_reserved=StockItem.quantity_reserved - allocation.quantity,
                        updated_at=now,
                    )
                    .execution_options(synchronize_session=False)
                )
            )
            if updated_rows != 1:
                raise _guard_failed('consumption', allocation.stock_item_id)
        session.add_all(
            StockMovement(
                id=uuid.uuid4(),
                stock_item_id=allocation.stock_item_id,
                sku_id=allocation.sku_id,
                kind=StockMovementKind.CONSUMPTION,
                quantity_delta=-allocation.quantity,
                reason=None,
                note='',
                actor_id=None,
                reference_id=reservation.id,
                created_at=now,
            )
            for allocation in allocations
        )
        return _finish(session, reservation, allocations, ReservationStatus.CONSUMED)


def expire_reservations(
    session: Session, *, now: datetime | None = None, batch_size: int = DEFAULT_EXPIRATION_BATCH_SIZE
) -> int:
    """Expire up to `batch_size` active reservations whose TTL elapsed; return how many.

    Each reservation is claimed and released in its own short transaction. `skip_locked` lets
    concurrent workers share the backlog and skip reservations that a consume or release
    command is handling right now; that command re-checks state after acquiring the lock.
    A reservation whose release fails is rolled back alone, logged, and not claimed again in
    this run, so one bad row cannot stall the backlog; a failing claim query propagates.
    """
    cutoff = now or utc_now()
    expired = 0
    failed_ids: list[uuid.UUID] = []
    for _ in range(batch_size):
        claimed_id: uuid.UUID | None = None
        try:
            with atomic(session):
                claim = select(Reservation).where(
                    Reservation.status == ReservationStatus.ACTIVE, Reservation.expires_at <= cutoff
                )
                if failed_ids:
                    claim = claim.where(Reservation.id.not_in(failed_ids))
                reservation = session.scalars(
                    claim.order_by(Reservation.expires_at, Reservation.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                    .execution_options(populate_existing=True)
                ).first()
                if reservation is None:
                    break
                claimed_id = reservation.id
                allocations = _lock_allocated_batches(session, reservation)
                _return_reserved_stock(session, allocations, cutoff)
                _finish(session, reservation, allocations, ReservationStatus.EXPIRED)
        except (InventoryError, SQLAlchemyError) as error:
            if claimed_id is None:
                raise
            failed_ids.append(claimed_id)
            logger.warning(
                'inventory.reservation_expiry_failed',
                extra={'reservation_id': str(claimed_id), 'error_type': type(error).__name__},
                exc_info=True,
            )
            continue
        expired += 1
    if expired or failed_ids:
        logger.info(
            'inventory.reservations_expired',
            extra={'expired_count': expired, 'failed_count': len(failed_ids)},
        )
    return expired


def _has_active_reservation(session: Session, order_id: uuid.UUID) -> bool:
    return bool(
        session.scalar(
            select(
                exists().where(
                    Reservation.order_id == order_id, Reservation.status == ReservationStatus.ACTIVE
                )
            )
        )
    )


def _duplicate_active_reservation(order_id: uuid.UUID) -> InvalidReservationRequestError:
    logger.info('inventory.reservation_rejected_duplicate', extra={'order_id': str(order_id)})
    return InvalidReservationRequestError(f'Order {order_id} already holds an active reservation.')


def _lock_active_reservation(session: Session, reservation_id: uuid.UUID) -> Reservation:
    reservation = session.scalars(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if reservation is None:
        raise ReservationNotFoundError(reservation_id)
    if reservation.status != ReservationStatus.ACTIVE:
        raise ReservationNotActiveError(reservation_id, reservation.status)
    return reservation


def _lock_allocated_batches(session: Session, reservation: Reservation) -> list[ReservationAllocation]:
    allocations = list(
        session.scalars(
            select(ReservationAllocation)
            .where(ReservationAllocation.reservation_id == reservation.id)
            .order_by(ReservationAllocation.id)
        )
    )
    session.execute(
        select(StockItem.id)
        .where(StockItem.id.in_([allocation.stock_item_id for allocation in allocations]))
        .order_by(StockItem.sku_id, StockItem.expires_at, StockItem.id)
        .with_for_update()
    ).all()
    return allocations


def _return_reserved_stock(
    session: Session, allocations: Sequence[ReservationAllocation], now: datetime
) -> None:
    for allocation in allocations:
        updated_rows = affected_rows(
            session.execute(
                update(StockItem)
                .where(
                    StockItem.id == allocation.stock_item_id,
                    StockItem.quantity_reserved >= allocation.quantity,
                )
                .values(quantity_reserved=StockItem.quantity_reserved - allocation.quantity, updated_at=now)
                .execution_options(synchronize_session=False)
            )
        )
        if updated_rows != 1:
            raise _guard_failed('release', allocation.stock_item_id)


def _guard_failed(operation: str, stock_item_id: uuid.UUID) -> ConcurrentStockChangeError:
    logger.error(
        'inventory.guarded_update_failed',
        extra={'operation': operation, 'stock_item_id': str(stock_item_id)},
    )
    return ConcurrentStockChangeError(f'Guarded {operation} update failed for stock item {stock_item_id}.')


def _finish(
    session: Session,
    reservation: Reservation,
    allocations: Sequence[ReservationAllocation],
    status: ReservationStatus,
) -> ReservationDTO:
    """Apply the terminal transition and record its event; runs inside the caller's transaction."""
    updated_rows = affected_rows(
        session.execute(
            update(Reservation)
            .where(Reservation.id == reservation.id, Reservation.status == ReservationStatus.ACTIVE)
            .values(status=status, updated_at=utc_now())
            .execution_options(synchronize_session=False)
        )
    )
    if updated_rows != 1:
        raise ReservationNotActiveError(reservation.id, reservation.status)
    allocation_dtos = tuple(
        AllocationDTO(allocation.stock_item_id, allocation.sku_id, allocation.quantity)
        for allocation in allocations
    )
    record_event(
        session,
        reservation_event(
            reservation_id=reservation.id,
            order_id=reservation.order_id,
            status=status,
            allocations=allocation_dtos,
        ),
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


def receive_stock(session: Session, *, receipt: StockReceiptInput) -> StockMovementDTO:
    """Add a received batch, or units to a known batch, and record an audited RECEIPT movement.

    Phase 1 skeleton. Planned behavior: validate the quantity and expiry, lock the batch under the
    shared protocol (`(sku_id, expires_at, id)`), insert or increment `quantity_on_hand`, record the
    movement with `reference_id = idempotency_key` and the `inventory.stock_received` event, all in
    one `atomic(session)`. Replaying the same key returns the original movement.
    """
    raise NotImplementedError('inventory.receive_stock is part of the Phase 1 skeleton.')


def adjust_stock(session: Session, *, adjustment: StockAdjustmentInput) -> StockMovementDTO:
    """Correct one batch's on-hand quantity (loss, damage, count) with an audited ADJUSTMENT movement.

    Phase 1 skeleton. Planned behavior: lock the batch, apply a guarded update that keeps
    `0 <= quantity_reserved <= quantity_on_hand` (else `AdjustmentBelowReservedError`), record the
    movement and the `inventory.stock_adjusted` event in the same transaction.
    """
    raise NotImplementedError('inventory.adjust_stock is part of the Phase 1 skeleton.')
