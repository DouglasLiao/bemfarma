"""Outbox and inbox tables, kept in the `messaging` PostgreSQL schema."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Identity,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from bemfarma.platform.messaging.constants import SCHEMA, OutboxStatus
from bemfarma.platform.messaging.contracts import JsonObject
from bemfarma.platform.persistence import Base, utc_now


class OutboxEvent(Base):
    """An event written in the same transaction as the state change it describes.

    The bigint primary key is the publication order; `event_id` is the public identity
    that consumers deduplicate on.
    """

    __tablename__ = 'outbox_event'
    __table_args__ = (
        CheckConstraint('version >= 0'),
        CheckConstraint('attempts >= 0'),
        Index('msg_outbox_pending_idx', 'id', postgresql_where=text("status = 'pending'")),
        Index('msg_outbox_due_idx', 'next_attempt_at', 'id', postgresql_where=text("status = 'pending'")),
        Index(
            'msg_outbox_pending_aggregate_idx',
            'aggregate_id',
            'id',
            postgresql_where=text("status = 'pending'"),
        ),
        {'schema': SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    event_id: Mapped[uuid.UUID] = mapped_column(unique=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(128))
    version: Mapped[int] = mapped_column(SmallInteger)
    aggregate_id: Mapped[uuid.UUID] = mapped_column(
        doc='Kafka key: events of one aggregate share a partition.'
    )
    payload: Mapped[JsonObject] = mapped_column(JSONB)
    occurred_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(16), default=OutboxStatus.PENDING)
    attempts: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str] = mapped_column(Text, default='')
    published_at: Mapped[datetime | None]
    next_attempt_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), doc='The relay leaves a pending event alone until this time (backoff).'
    )


class InboxEntry(Base):
    """Proof that `consumer` applied `event_id`; written with the consumer's local effects."""

    __tablename__ = 'inbox_entry'
    __table_args__ = (
        UniqueConstraint('consumer', 'event_id', name='msg_inbox_consumer_event_uniq'),
        {'schema': SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    consumer: Mapped[str] = mapped_column(String(128))
    event_id: Mapped[uuid.UUID]
    event_type: Mapped[str] = mapped_column(String(128))
    processed_at: Mapped[datetime] = mapped_column(default=utc_now)
