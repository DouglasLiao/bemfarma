"""Add the audited stock movement table (Phase 1 skeleton).

Revision ID: 0d821aa22225
Revises: 2000b413d708
Create Date: 2026-12-12 22:07:34.626417+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0d821aa22225'
down_revision: str | Sequence[str] | None = '2000b413d708'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'stock_movement',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('stock_item_id', sa.Uuid(), nullable=False),
        sa.Column('sku_id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('quantity_delta', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=16), nullable=True),
        sa.Column('note', sa.String(length=500), nullable=False),
        sa.Column('actor_id', sa.Uuid(), nullable=True),
        sa.Column('reference_id', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('quantity_delta <> 0', name='inventory_movement_delta_nonzero'),
        sa.ForeignKeyConstraint(
            ['stock_item_id'],
            ['inventory.stock_item.id'],
            name='inventory_movement_stock_item_fk',
            initially='DEFERRED',
            deferrable=True,
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('kind', 'reference_id', name='inventory_movement_kind_reference_uq'),
        schema='inventory',
    )
    op.create_index(
        'inv_movement_sku_idx', 'stock_movement', ['sku_id', 'created_at'], unique=False, schema='inventory'
    )
    op.create_index(
        'inv_movement_stock_item_idx',
        'stock_movement',
        ['stock_item_id', 'created_at'],
        unique=False,
        schema='inventory',
    )


def downgrade() -> None:
    op.drop_index('inv_movement_stock_item_idx', table_name='stock_movement', schema='inventory')
    op.drop_index('inv_movement_sku_idx', table_name='stock_movement', schema='inventory')
    op.drop_table('stock_movement', schema='inventory')
