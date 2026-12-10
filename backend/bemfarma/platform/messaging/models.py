"""Outbox and inbox tables, kept in the `messaging` PostgreSQL schema."""

import uuid

from django.db import models

from bemfarma.platform.messaging.constants import SCHEMA, OutboxStatus


def schema_table(table: str) -> str:
    return f'{SCHEMA}"."{table}'


class OutboxEvent(models.Model):
    """An event written in the same transaction as the state change it describes.

    The bigint primary key is the publication order; `event_id` is the public identity
    that consumers deduplicate on.
    """

    id = models.BigAutoField(primary_key=True)
    event_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event_type = models.CharField(max_length=128)
    version = models.PositiveSmallIntegerField()
    aggregate_id = models.UUIDField(help_text='Kafka key: events of one aggregate share a partition.')
    payload = models.JSONField()
    occurred_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=OutboxStatus.choices, default=OutboxStatus.PENDING)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default='')
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = schema_table('outbox_event')
        indexes = [
            models.Index(
                fields=['id'],
                name='msg_outbox_pending_idx',
                condition=models.Q(status=OutboxStatus.PENDING),
            ),
        ]

    def __str__(self) -> str:
        return f'{self.event_type} v{self.version} ({self.event_id})'


class InboxEntry(models.Model):
    """Proof that `consumer` applied `event_id`; written with the consumer's local effects."""

    id = models.BigAutoField(primary_key=True)
    consumer = models.CharField(max_length=128)
    event_id = models.UUIDField()
    event_type = models.CharField(max_length=128)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = schema_table('inbox_entry')
        constraints = [
            models.UniqueConstraint(fields=['consumer', 'event_id'], name='msg_inbox_consumer_event_uniq'),
        ]

    def __str__(self) -> str:
        return f'{self.consumer}: {self.event_id}'
