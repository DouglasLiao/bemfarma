"""Baseline pricing schema: prices, promotions, coupons, and medication policies (Phase 2 skeleton).

Revision ID: 5c1e7d2a9b40
Revises:
Create Date: 2026-12-12 22:07:35.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '5c1e7d2a9b40'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ('pricing',)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS pricing')
    op.create_table(
        'coupon',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('code', sa.String(length=32), nullable=False),
        sa.Column('discount_kind', sa.String(length=16), nullable=False),
        sa.Column('discount_value', sa.Integer(), nullable=False),
        sa.Column('stackable', sa.Boolean(), nullable=False),
        sa.Column('max_redemptions', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('discount_value > 0', name='pricing_coupon_value_positive'),
        sa.CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='pricing_coupon_period_valid'
        ),
        sa.CheckConstraint(
            'max_redemptions IS NULL OR max_redemptions > 0', name='pricing_coupon_max_redemptions_positive'
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code', name='pricing_coupon_code_uq'),
        schema='pricing',
    )
    op.create_table(
        'medication_policy',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('requires_pmc', sa.Boolean(), nullable=False),
        sa.Column('max_units_per_cpf', sa.Integer(), nullable=True),
        sa.Column('window_days', sa.Integer(), nullable=True),
        sa.Column('source', sa.String(length=200), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            'max_units_per_cpf IS NULL OR max_units_per_cpf > 0', name='pricing_policy_max_units_positive'
        ),
        sa.CheckConstraint('version > 0', name='pricing_policy_version_positive'),
        sa.CheckConstraint('window_days IS NULL OR window_days > 0', name='pricing_policy_window_positive'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('product_id', 'version', name='pricing_policy_product_version_uq'),
        schema='pricing',
    )
    op.create_index(
        'pricing_policy_lookup_idx',
        'medication_policy',
        ['product_id', 'effective_from'],
        unique=False,
        schema='pricing',
    )
    op.create_table(
        'product_price',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('tier', sa.String(length=8), nullable=False),
        sa.Column('price_cents', sa.Integer(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='pricing_product_price_period_valid'
        ),
        sa.CheckConstraint('price_cents > 0', name='pricing_product_price_positive'),
        sa.PrimaryKeyConstraint('id'),
        schema='pricing',
    )
    op.create_index(
        'pricing_product_price_lookup_idx',
        'product_price',
        ['product_id', 'tier', 'effective_from'],
        unique=False,
        schema='pricing',
    )
    op.create_table(
        'promotion',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('product_id', sa.Uuid(), nullable=False),
        sa.Column('discount_kind', sa.String(length=16), nullable=False),
        sa.Column('discount_value', sa.Integer(), nullable=False),
        sa.Column('stackable', sa.Boolean(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('discount_value > 0', name='pricing_promotion_value_positive'),
        sa.CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='pricing_promotion_period_valid'
        ),
        sa.PrimaryKeyConstraint('id'),
        schema='pricing',
    )
    op.create_index(
        'pricing_promotion_lookup_idx',
        'promotion',
        ['product_id', 'is_active', 'effective_from'],
        unique=False,
        schema='pricing',
    )


def downgrade() -> None:
    op.drop_index('pricing_promotion_lookup_idx', table_name='promotion', schema='pricing')
    op.drop_table('promotion', schema='pricing')
    op.drop_index('pricing_product_price_lookup_idx', table_name='product_price', schema='pricing')
    op.drop_table('product_price', schema='pricing')
    op.drop_index('pricing_policy_lookup_idx', table_name='medication_policy', schema='pricing')
    op.drop_table('medication_policy', schema='pricing')
    op.drop_table('coupon', schema='pricing')
    op.execute('DROP SCHEMA IF EXISTS pricing')
