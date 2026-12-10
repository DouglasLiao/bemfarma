"""Baseline accounts schema, identical to the last Django migration (ADR 0015).

Revision ID: 7648aa1c8022
Revises:
Create Date: 2026-12-10 15:26:04.799279+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '7648aa1c8022'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ('accounts',)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS accounts')
    op.create_table(
        'user',
        sa.Column('password', sa.String(128), nullable=False),
        sa.Column('last_login', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('email', sa.String(254), nullable=False, unique=True),
        sa.Column('full_name', sa.String(150), nullable=False),
        sa.Column('cpf', sa.String(11), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('is_staff', sa.Boolean(), nullable=False),
        sa.Column('is_superuser', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        schema='accounts',
    )
    op.create_index(
        'accounts_user_cpf_uq',
        'user',
        ['cpf'],
        unique=True,
        schema='accounts',
        postgresql_where=sa.text("NOT (cpf = '')"),
    )
    op.create_index(
        'user_email_54dc62b2_like',
        'user',
        ['email'],
        schema='accounts',
        postgresql_ops={'email': 'varchar_pattern_ops'},
    )
    op.create_table(
        'address',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('recipient_name', sa.String(150), nullable=False),
        sa.Column('postal_code', sa.String(8), nullable=False),
        sa.Column('street', sa.String(200), nullable=False),
        sa.Column('number', sa.String(20), nullable=False),
        sa.Column('complement', sa.String(100), nullable=False),
        sa.Column('district', sa.String(100), nullable=False),
        sa.Column('city', sa.String(100), nullable=False),
        sa.Column('state', sa.String(2), nullable=False),
        sa.Column('is_default', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['accounts.user.id'],
            name='address_user_id_c030de7d_fk_user_id',
            deferrable=True,
            initially='DEFERRED',
        ),
        schema='accounts',
    )
    op.create_index(
        'accounts_address_one_default_uq',
        'address',
        ['user_id'],
        unique=True,
        schema='accounts',
        postgresql_where=sa.text('is_default'),
    )
    op.create_index('address_user_id_c030de7d', 'address', ['user_id'], schema='accounts')
    op.create_table(
        'refresh_token',
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('family_id', sa.Uuid(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['accounts.user.id'],
            name='refresh_token_user_id_1d7a63ac_fk_user_id',
            deferrable=True,
            initially='DEFERRED',
        ),
        schema='accounts',
    )
    op.create_index('refresh_token_user_id_1d7a63ac', 'refresh_token', ['user_id'], schema='accounts')
    op.create_index('accounts_refresh_family_idx', 'refresh_token', ['family_id'], schema='accounts')


def downgrade() -> None:
    op.drop_table('refresh_token', schema='accounts')
    op.drop_table('address', schema='accounts')
    op.drop_table('user', schema='accounts')
    op.execute('DROP SCHEMA IF EXISTS accounts')
