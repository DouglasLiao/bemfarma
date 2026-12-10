"""Baseline catalog schema, identical to the last Django migration (ADR 0015).

Revision ID: b1fe0aa61822
Revises:
Create Date: 2026-12-10 15:26:05.148031+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'b1fe0aa61822'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ('catalog',)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS catalog')
    op.create_table(
        'product',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('sku_code', sa.String(32), nullable=False, unique=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('active_ingredient', sa.String(200), nullable=False),
        sa.Column('concentration', sa.String(100), nullable=False),
        sa.Column('presentation', sa.String(200), nullable=False),
        sa.Column('manufacturer', sa.String(200), nullable=False),
        sa.Column('anvisa_registration', sa.String(32), nullable=False),
        sa.Column('ean', sa.String(13), nullable=False, unique=True),
        sa.Column('label_classification', sa.String(8), nullable=False),
        sa.Column('product_type', sa.String(16), nullable=False),
        sa.Column('continuous_use', sa.Boolean(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        schema='catalog',
    )
    op.create_index(
        'product_sku_code_e9150eb0_like',
        'product',
        ['sku_code'],
        schema='catalog',
        postgresql_ops={'sku_code': 'varchar_pattern_ops'},
    )
    op.create_index(
        'product_ean_28da65a0_like',
        'product',
        ['ean'],
        schema='catalog',
        postgresql_ops={'ean': 'varchar_pattern_ops'},
    )
    op.create_index('catalog_product_listing_idx', 'product', ['is_active', 'name', 'id'], schema='catalog')
    op.create_table(
        'pmc_entry',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('state', sa.String(2), nullable=False),
        sa.Column('max_price_cents', sa.Integer(), nullable=False),
        sa.Column('source', sa.String(200), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('max_price_cents >= 0'),
        sa.CheckConstraint('max_price_cents > 0', name='catalog_pmc_price_positive'),
        sa.CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='catalog_pmc_period_valid'
        ),
        sa.ForeignKeyConstraint(
            ['product_id'],
            ['catalog.product.id'],
            name='pmc_entry_product_id_3954dfac_fk_product_id',
            deferrable=True,
            initially='DEFERRED',
        ),
        schema='catalog',
    )
    op.create_index('pmc_entry_product_id_3954dfac', 'pmc_entry', ['product_id'], schema='catalog')
    op.create_index(
        'catalog_pmc_lookup_idx', 'pmc_entry', ['product_id', 'state', 'effective_from'], schema='catalog'
    )


def downgrade() -> None:
    op.drop_table('pmc_entry', schema='catalog')
    op.drop_table('product', schema='catalog')
    op.execute('DROP SCHEMA IF EXISTS catalog')
