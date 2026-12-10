"""Private persistence models of the inventory context.

Models stay private to this module and live in the `inventory` PostgreSQL schema.
Other contexts reference them only through UUID soft links (ADR 0013).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from bemfarma.modules.inventory.constants import SCHEMA, ReservationStatus
from bemfarma.platform.persistence import Base, TimestampedMixin


class StockItem(TimestampedMixin, Base):
    """Physical stock of one SKU batch with its own expiry date."""

    __tablename__ = 'stock_item'
    __table_args__ = (
        CheckConstraint('quantity_on_hand >= 0'),
        CheckConstraint('quantity_reserved >= 0'),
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
    batch_code: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[date]
    quantity_on_hand: Mapped[int]
    quantity_reserved: Mapped[int] = mapped_column(default=0)


class Reservation(TimestampedMixin, Base):
    """Stock held for one order until it is consumed, released, or expires."""

    __tablename__ = 'reservation'
    __table_args__ = (
        Index('inv_reservation_exp_idx', 'status', 'expires_at'),
        Index('inv_reservation_order_idx', 'order_id'),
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
        CheckConstraint('quantity >= 0'),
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
