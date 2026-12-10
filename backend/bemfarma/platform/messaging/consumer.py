"""Broker-independent handling of one consumed record: decode, apply once, retry, dead-letter."""

import logging
import time

from sqlalchemy.orm import Session

from bemfarma.platform.messaging.constants import (
    DEFAULT_MAX_HANDLER_ATTEMPTS,
    DEFAULT_RETRY_BACKOFF_SECONDS,
    MAX_ERROR_LENGTH,
    ConsumeOutcome,
)
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.exceptions import InvalidEnvelopeError
from bemfarma.platform.messaging.inbox import apply_once
from bemfarma.platform.messaging.ports import DeadLetterPublisher, EventHandler

logger = logging.getLogger(__name__)


def consume_record(
    session: Session,
    *,
    consumer: str,
    topic: str,
    key: bytes | None,
    value: bytes | None,
    handler: EventHandler,
    dead_letters: DeadLetterPublisher,
    max_attempts: int = DEFAULT_MAX_HANDLER_ATTEMPTS,
    backoff_seconds: float = DEFAULT_RETRY_BACKOFF_SECONDS,
) -> ConsumeOutcome:
    """Process one record; the caller commits the Kafka offset only after this returns.

    Malformed envelopes go straight to the dead-letter topic. Handler failures are retried up to
    `max_attempts` times with linear backoff, then dead-lettered so one poison record cannot
    block its partition.
    """
    try:
        envelope = EventEnvelope.from_json(value)
    except InvalidEnvelopeError as error:
        logger.error('messaging.envelope_invalid', extra={'consumer': consumer, 'topic': topic})
        dead_letters.dead_letter(topic=topic, key=key, value=value, reason=str(error)[:MAX_ERROR_LENGTH])
        return ConsumeOutcome.DEAD_LETTERED

    reason = ''
    for attempt in range(1, max_attempts + 1):
        try:
            applied = apply_once(session, consumer=consumer, envelope=envelope, handler=handler)
        except Exception as error:  # noqa: BLE001 - every handler failure is retried, then dead-lettered
            reason = repr(error)[:MAX_ERROR_LENGTH]
            logger.warning(
                'messaging.handler_failed',
                extra={'consumer': consumer, 'event_id': str(envelope.event_id), 'attempt': attempt},
            )
            if attempt < max_attempts:
                time.sleep(backoff_seconds * attempt)
            continue
        return ConsumeOutcome.PROCESSED if applied else ConsumeOutcome.DUPLICATE

    logger.error(
        'messaging.event_dead_lettered',
        extra={'consumer': consumer, 'event_id': str(envelope.event_id), 'attempts': max_attempts},
    )
    dead_letters.dead_letter(topic=topic, key=key, value=value, reason=reason)
    return ConsumeOutcome.DEAD_LETTERED
