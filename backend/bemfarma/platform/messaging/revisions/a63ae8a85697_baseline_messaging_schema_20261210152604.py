"""Baseline messaging schema, identical to the last Django migration (ADR 0015).

Revision ID: a63ae8a85697
Revises:
Create Date: 2026-12-10 15:26:04.360913+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'a63ae8a85697'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ('messaging',)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS messaging')
    op.create_table(
        'inbox_entry',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column('consumer', sa.String(128), nullable=False),
        sa.Column('event_id', sa.Uuid(), nullable=False),
        sa.Column('event_type', sa.String(128), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('consumer', 'event_id', name='msg_inbox_consumer_event_uniq'),
        schema='messaging',
    )
    op.create_table(
        'outbox_event',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column('event_id', sa.Uuid(), nullable=False, unique=True),
        sa.Column('event_type', sa.String(128), nullable=False),
        sa.Column('version', sa.SmallInteger(), nullable=False),
        sa.Column('aggregate_id', sa.Uuid(), nullable=False),
        sa.Column('payload', postgresql.JSONB(), nullable=False),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(16), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('last_error', sa.Text(), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('version >= 0'),
        sa.CheckConstraint('attempts >= 0'),
        schema='messaging',
    )
    op.create_index(
        'msg_outbox_pending_idx',
        'outbox_event',
        ['id'],
        schema='messaging',
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table('outbox_event', schema='messaging')
    op.drop_table('inbox_entry', schema='messaging')
    op.execute('DROP SCHEMA IF EXISTS messaging')
