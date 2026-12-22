"""Schedule outbox retries: `next_attempt_at` and the indexes of the relay's due-row query.

Revision ID: 2dee1c54f886
Revises: a63ae8a85697
Create Date: 2026-12-22 12:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '2dee1c54f886'
down_revision: str | Sequence[str] | None = 'a63ae8a85697'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        'outbox_event',
        sa.Column(
            'next_attempt_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        schema='messaging',
    )
    op.create_index(
        'msg_outbox_due_idx',
        'outbox_event',
        ['next_attempt_at', 'id'],
        schema='messaging',
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        'msg_outbox_pending_aggregate_idx',
        'outbox_event',
        ['aggregate_id', 'id'],
        schema='messaging',
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index('msg_outbox_pending_aggregate_idx', table_name='outbox_event', schema='messaging')
    op.drop_index('msg_outbox_due_idx', table_name='outbox_event', schema='messaging')
    op.drop_column('outbox_event', 'next_attempt_at', schema='messaging')
