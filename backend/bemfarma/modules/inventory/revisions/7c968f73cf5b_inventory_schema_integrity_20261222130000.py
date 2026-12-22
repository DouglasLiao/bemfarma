"""Inventory schema integrity: one active reservation per order, per-batch movements, named CHECKs.

Revision ID: 7c968f73cf5b
Revises: 0d821aa22225
Create Date: 2026-12-22 13:00:00.000000+00:00

The baseline created three unnamed CHECK constraints, which PostgreSQL named
`<table>_<column>_check`; they are renamed in place, without re-validating rows. The value sets
are spelled out so this revision stays frozen if the enums in `constants.py` change later.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '7c968f73cf5b'
down_revision: str | Sequence[str] | None = '0d821aa22225'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = 'inventory'
# (table, PostgreSQL's automatic name, explicit name)
RENAMED_CHECKS = (
    ('stock_item', 'stock_item_quantity_on_hand_check', 'inventory_stock_item_on_hand_nonnegative'),
    ('stock_item', 'stock_item_quantity_reserved_check', 'inventory_stock_item_reserved_nonnegative'),
    (
        'reservation_allocation',
        'reservation_allocation_quantity_check',
        'inventory_allocation_quantity_nonnegative',
    ),
)


def rename_constraint(table: str, old_name: str, new_name: str) -> None:
    op.execute(f'ALTER TABLE {SCHEMA}.{table} RENAME CONSTRAINT {old_name} TO {new_name}')


def upgrade() -> None:
    for table, old_name, new_name in RENAMED_CHECKS:
        rename_constraint(table, old_name, new_name)

    op.create_check_constraint(
        'inventory_reservation_status_valid',
        'reservation',
        "status IN ('ACTIVE', 'CONSUMED', 'EXPIRED', 'RELEASED')",
        schema=SCHEMA,
    )
    op.create_index(
        'inventory_reservation_one_active_per_order_uq',
        'reservation',
        ['order_id'],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )

    op.create_check_constraint(
        'inventory_movement_kind_valid',
        'stock_movement',
        "kind IN ('RECEIPT', 'ADJUSTMENT', 'CONSUMPTION', 'RETURN')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        'inventory_movement_reason_valid',
        'stock_movement',
        "reason IS NULL OR reason IN ('LOSS', 'DAMAGE', 'COUNT')",
        schema=SCHEMA,
    )
    op.drop_constraint(
        'inventory_movement_kind_reference_uq', 'stock_movement', type_='unique', schema=SCHEMA
    )
    op.create_unique_constraint(
        'inventory_movement_kind_reference_batch_uq',
        'stock_movement',
        ['kind', 'reference_id', 'stock_item_id'],
        schema=SCHEMA,
    )
    # No command writes a movement without a reference yet; this fails loudly if a row does.
    op.alter_column('stock_movement', 'reference_id', existing_type=sa.Uuid(), nullable=False, schema=SCHEMA)


def downgrade() -> None:
    op.alter_column('stock_movement', 'reference_id', existing_type=sa.Uuid(), nullable=True, schema=SCHEMA)
    op.drop_constraint(
        'inventory_movement_kind_reference_batch_uq', 'stock_movement', type_='unique', schema=SCHEMA
    )
    # Fails if a multi-batch consumption already recorded several rows for one reservation; the
    # older key cannot represent them, so such data must be resolved before downgrading.
    op.create_unique_constraint(
        'inventory_movement_kind_reference_uq', 'stock_movement', ['kind', 'reference_id'], schema=SCHEMA
    )
    op.drop_constraint('inventory_movement_reason_valid', 'stock_movement', type_='check', schema=SCHEMA)
    op.drop_constraint('inventory_movement_kind_valid', 'stock_movement', type_='check', schema=SCHEMA)

    op.drop_index('inventory_reservation_one_active_per_order_uq', table_name='reservation', schema=SCHEMA)
    op.drop_constraint('inventory_reservation_status_valid', 'reservation', type_='check', schema=SCHEMA)

    for table, old_name, new_name in reversed(RENAMED_CHECKS):
        rename_constraint(table, new_name, old_name)
