"""Constants of the messaging platform (outbox, relay, inbox)."""

import re

from django.db import models

SCHEMA = 'messaging'

TOPIC_PREFIX = 'bemfarma'
DEAD_LETTER_SUFFIX = '.dlq'
EVENT_TYPE_PATTERN = re.compile(r'^[a-z][a-z_]*\.[a-z][a-z_]*$')

HEADER_EVENT_ID = 'event_id'
HEADER_EVENT_TYPE = 'event_type'
HEADER_EVENT_VERSION = 'event_version'
HEADER_DEAD_LETTER_REASON = 'dead_letter_reason'

# Relay: one relay at a time keeps per-aggregate publication order (transaction-scoped advisory lock).
RELAY_ADVISORY_LOCK_KEY = 7_141_001
DEFAULT_RELAY_BATCH_SIZE = 100
DEFAULT_MAX_PUBLISH_ATTEMPTS = 10
DEFAULT_PUBLISH_TIMEOUT_SECONDS = 10.0
MAX_ERROR_LENGTH = 1000

# Consumers: bounded local retries before a record goes to the dead-letter topic.
DEFAULT_MAX_HANDLER_ATTEMPTS = 5
DEFAULT_RETRY_BACKOFF_SECONDS = 0.5
DEFAULT_CONSUMER_POLL_SECONDS = 1.0


class OutboxStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    PUBLISHED = 'published', 'Published'
    DEAD = 'dead', 'Dead (publish attempts exhausted)'


class ConsumeOutcome(models.TextChoices):
    PROCESSED = 'processed', 'Processed'
    DUPLICATE = 'duplicate', 'Duplicate (already in the inbox)'
    DEAD_LETTERED = 'dead_lettered', 'Sent to the dead-letter topic'
