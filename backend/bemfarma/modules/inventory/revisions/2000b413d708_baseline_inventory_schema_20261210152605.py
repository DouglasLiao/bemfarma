"""Baseline inventory schema, identical to the last Django migration (ADR 0015).

Revision ID: 2000b413d708
Revises:
Create Date: 2026-12-10 15:26:05.498349+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '2000b413d708'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ('inventory',)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS inventory')
    op.create_table(
        'reservation',
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.String(16), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        schema='inventory',
    )
    op.create_table(
        'stock_item',
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('sku_id', sa.Uuid(), nullable=False),
        sa.Column('batch_code', sa.String(64), nullable=False),
        sa.Column('expires_at', sa.Date(), nullable=False),
        sa.Column('quantity_on_hand', sa.Integer(), nullable=False),
        sa.Column('quantity_reserved', sa.Integer(), nullable=False),
        sa.CheckConstraint('quantity_on_hand >= 0'),
        sa.CheckConstraint('quantity_reserved >= 0'),
        sa.CheckConstraint(
            'quantity_reserved <= quantity_on_hand', name='inventory_stock_item_reserved_lte_on_hand'
        ),
        sa.UniqueConstraint('sku_id', 'batch_code', name='inventory_stock_item_sku_batch_uq'),
        schema='inventory',
    )
    op.create_table(
        'reservation_allocation',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('sku_id', sa.Uuid(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('reservation_id', sa.Uuid(), nullable=False),
        sa.Column('stock_item_id', sa.Uuid(), nullable=False),
        sa.CheckConstraint('quantity >= 0'),
        sa.CheckConstraint('quantity > 0', name='inventory_allocation_quantity_positive'),
        sa.UniqueConstraint(
            'reservation_id', 'stock_item_id', name='inventory_allocation_reservation_batch_uq'
        ),
        sa.ForeignKeyConstraint(
            ['reservation_id'],
            ['inventory.reservation.id'],
            name='reservation_allocati_reservation_id_309e1f61_fk_reservati',
            deferrable=True,
            initially='DEFERRED',
        ),
        sa.ForeignKeyConstraint(
            ['stock_item_id'],
            ['inventory.stock_item.id'],
            name='reservation_allocation_stock_item_id_b841d3a9_fk_stock_item_id',
            deferrable=True,
            initially='DEFERRED',
        ),
        schema='inventory',
    )
    op.create_index('inv_reservation_exp_idx', 'reservation', ['status', 'expires_at'], schema='inventory')
    op.create_index('inv_reservation_order_idx', 'reservation', ['order_id'], schema='inventory')
    op.create_index(
        'inv_stock_item_fefo_idx', 'stock_item', ['sku_id', 'expires_at', 'id'], schema='inventory'
    )
    op.create_index(
        'reservation_allocation_reservation_id_309e1f61',
        'reservation_allocation',
        ['reservation_id'],
        schema='inventory',
    )
    op.create_index(
        'reservation_allocation_stock_item_id_b841d3a9',
        'reservation_allocation',
        ['stock_item_id'],
        schema='inventory',
    )


def downgrade() -> None:
    op.drop_table('reservation_allocation', schema='inventory')
    op.drop_table('stock_item', schema='inventory')
    op.drop_table('reservation', schema='inventory')
    op.execute('DROP SCHEMA IF EXISTS inventory')
