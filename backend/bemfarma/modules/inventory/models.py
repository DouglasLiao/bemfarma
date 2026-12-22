"""Private persistence models of the inventory context.

Models stay private to this module and live in the `inventory` PostgreSQL schema.
Other contexts reference them only through UUID soft links (ADR 0013).
"""

import uuid
from collections.abc import Iterable
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from bemfarma.modules.inventory.constants import (
    BATCH_CODE_MAX_LENGTH,
    MOVEMENT_NOTE_MAX_LENGTH,
    SCHEMA,
    AdjustmentReason,
    ReservationStatus,
    StockMovementKind,
)
from bemfarma.platform.persistence import Base, TimestampedMixin, utc_now


def _one_of(column: str, values: Iterable[StrEnum]) -> str:
    """SQL predicate restricting `column` to the enum's values; the revision spells them out."""
    quoted = ', '.join(f"'{value}'" for value in values)
    return f'{column} IN ({quoted})'


class StockItem(TimestampedMixin, Base):
    """Physical stock of one SKU batch with its own expiry date."""

    __tablename__ = 'stock_item'
    __table_args__ = (
        CheckConstraint('quantity_on_hand >= 0', name='inventory_stock_item_on_hand_nonnegative'),
        CheckConstraint('quantity_reserved >= 0', name='inventory_stock_item_reserved_nonnegative'),
        CheckConstraint(
            'quantity_reserved <= quantity_on_hand', name='inventory_stock_item_reserved_lte_on_hand'
        ),
        UniqueConstraint('sku_id', 'batch_code', name='inventory_stock_item_sku_batch_uq'),
        Index('inv_stock_item_fefo_idx', 'sku_id', 'expires_at', 'id'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sku_id: Mapped[uuid.UUID] = mapped_column(
        doc='Soft link to the catalog product (no physical foreign key).'
    )
    batch_code: Mapped[str] = mapped_column(String(BATCH_CODE_MAX_LENGTH))
    expires_at: Mapped[date]
    quantity_on_hand: Mapped[int]
    quantity_reserved: Mapped[int] = mapped_column(default=0)


class Reservation(TimestampedMixin, Base):
    """Stock held for one order until it is consumed, released, or expires."""

    __tablename__ = 'reservation'
    __table_args__ = (
        Index('inv_reservation_exp_idx', 'status', 'expires_at'),
        Index('inv_reservation_order_idx', 'order_id'),
        Index(
            'inventory_reservation_one_active_per_order_uq',
            'order_id',
            unique=True,
            postgresql_where=text(f"status = '{ReservationStatus.ACTIVE}'"),
        ),
        CheckConstraint(_one_of('status', ReservationStatus), name='inventory_reservation_status_valid'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        doc='Soft link to the ordering context (no physical foreign key).'
    )
    status: Mapped[str] = mapped_column(String(16), default=ReservationStatus.ACTIVE)
    expires_at: Mapped[datetime]


class ReservationAllocation(Base):
    """Quantity of one batch held by a reservation."""

    __tablename__ = 'reservation_allocation'
    __table_args__ = (
        CheckConstraint('quantity >= 0', name='inventory_allocation_quantity_nonnegative'),
        CheckConstraint('quantity > 0', name='inventory_allocation_quantity_positive'),
        UniqueConstraint('reservation_id', 'stock_item_id', name='inventory_allocation_reservation_batch_uq'),
        Index('reservation_allocation_reservation_id_309e1f61', 'reservation_id'),
        Index('reservation_allocation_stock_item_id_b841d3a9', 'stock_item_id'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sku_id: Mapped[uuid.UUID]
    quantity: Mapped[int]
    reservation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            f'{SCHEMA}.reservation.id',
            name='reservation_allocati_reservation_id_309e1f61_fk_reservati',
            deferrable=True,
            initially='DEFERRED',
        ),
    )
    stock_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            f'{SCHEMA}.stock_item.id',
            name='reservation_allocation_stock_item_id_b841d3a9_fk_stock_item_id',
            deferrable=True,
            initially='DEFERRED',
        ),
    )


class StockMovement(Base):
    """Append-only audit record of one change to a batch's on-hand quantity (Phase 1).

    `reference_id` identifies the business fact behind the movement (a reservation, a return, or
    the owner's idempotency key); `(kind, reference_id, stock_item_id)` is unique so the same fact
    cannot move one batch twice, which prevents duplicate restocking, while a multi-batch
    consumption still records one movement per batch.
    """

    __tablename__ = 'stock_movement'
    __table_args__ = (
        CheckConstraint('quantity_delta <> 0', name='inventory_movement_delta_nonzero'),
        CheckConstraint(_one_of('kind', StockMovementKind), name='inventory_movement_kind_valid'),
        CheckConstraint(
            f'reason IS NULL OR {_one_of("reason", AdjustmentReason)}', name='inventory_movement_reason_valid'
        ),
        UniqueConstraint(
            'kind', 'reference_id', 'stock_item_id', name='inventory_movement_kind_reference_batch_uq'
        ),
        Index('inv_movement_stock_item_idx', 'stock_item_id', 'created_at'),
        Index('inv_movement_sku_idx', 'sku_id', 'created_at'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    stock_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            f'{SCHEMA}.stock_item.id',
            name='inventory_movement_stock_item_fk',
            deferrable=True,
            initially='DEFERRED',
        ),
    )
    sku_id: Mapped[uuid.UUID]
    kind: Mapped[str] = mapped_column(String(16), doc='A StockMovementKind value.')
    quantity_delta: Mapped[int] = mapped_column(doc='Signed change to quantity_on_hand.')
    reason: Mapped[str | None] = mapped_column(String(16), doc='An AdjustmentReason value, for adjustments.')
    note: Mapped[str] = mapped_column(String(MOVEMENT_NOTE_MAX_LENGTH), default='')
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        doc='Soft link to the staff user (accounts); empty for system movements.'
    )
    reference_id: Mapped[uuid.UUID] = mapped_column(
        doc='The business fact behind the movement: reservation id or owner idempotency key.'
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
