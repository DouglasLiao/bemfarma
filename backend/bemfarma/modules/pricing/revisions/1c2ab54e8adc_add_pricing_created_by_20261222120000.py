"""Record the staff author of prices, promotions, coupons, and medication policies.

`created_by` is a soft link to the accounts user (ADR 0003, ADR 0013), with no foreign key. The
columns are NOT NULL without a default: the Phase 2 write commands are unimplemented, so these
tables hold no rows yet and every future row must name its author.

Revision ID: 1c2ab54e8adc
Revises: 5c1e7d2a9b40
Create Date: 2026-12-22 12:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '1c2ab54e8adc'
down_revision: str | Sequence[str] | None = '5c1e7d2a9b40'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AUDITED_TABLES = ('coupon', 'medication_policy', 'product_price', 'promotion')


def upgrade() -> None:
    for table in AUDITED_TABLES:
        op.add_column(table, sa.Column('created_by', sa.Uuid(), nullable=False), schema='pricing')


def downgrade() -> None:
    for table in reversed(AUDITED_TABLES):
        op.drop_column(table, 'created_by', schema='pricing')
