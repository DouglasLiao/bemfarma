"""Outbox relay: publish committed events to Kafka, at least once, in outbox order."""

import logging
from dataclasses import dataclass

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from bemfarma.platform.database import affected_rows, atomic
from bemfarma.platform.messaging.constants import (
    DEFAULT_MAX_PUBLISH_ATTEMPTS,
    DEFAULT_RELAY_BATCH_SIZE,
    MAX_ERROR_LENGTH,
    RELAY_ADVISORY_LOCK_KEY,
    OutboxStatus,
)
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.messaging.ports import EventPublisher
from bemfarma.platform.persistence import utc_now

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RelayResult:
    published: int = 0
    failed: int = 0
    dead: int = 0
    skipped: bool = False


def relay_outbox(
    session: Session,
    publisher: EventPublisher,
    *,
    batch_size: int = DEFAULT_RELAY_BATCH_SIZE,
    max_attempts: int = DEFAULT_MAX_PUBLISH_ATTEMPTS,
) -> RelayResult:
    """Publish up to `batch_size` pending events, oldest first.

    A transaction-scoped advisory lock admits one relay at a time, which keeps publication in
    outbox order. Rows are marked published only after the broker acknowledged them; a crash in
    between republishes them, so consumers must deduplicate (inbox). An event that fails
    `max_attempts` times is marked dead and stays in the table for inspection and replay.
    """
    with atomic(session):
        acquired = session.execute(
            text('SELECT pg_try_advisory_xact_lock(:key)'), {'key': RELAY_ADVISORY_LOCK_KEY}
        ).scalar_one()
        if not acquired:
            logger.info('messaging.relay_skipped_lock_held')
            return RelayResult(skipped=True)

        rows = list(
            session.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.status == OutboxStatus.PENDING)
                .order_by(OutboxEvent.id)
                .limit(batch_size)
            )
        )
        if not rows:
            return RelayResult()

        reports = {report.event_id: report for report in publisher.publish([_envelope(row) for row in rows])}
        now = utc_now()
        published = failed = dead = 0
        for row in rows:
            row.attempts += 1
            report = reports.get(row.event_id)
            if report is not None and report.delivered:
                row.status = OutboxStatus.PUBLISHED
                row.published_at = now
                row.last_error = ''
                published += 1
                continue
            row.last_error = (report.error if report is not None else 'no delivery report') or ''
            row.last_error = row.last_error[:MAX_ERROR_LENGTH]
            if row.attempts >= max_attempts:
                row.status = OutboxStatus.DEAD
                dead += 1
                logger.error(
                    'messaging.event_dead',
                    extra={
                        'event_id': str(row.event_id),
                        'event_type': row.event_type,
                        'attempts': row.attempts,
                    },
                )
            else:
                failed += 1
                logger.warning(
                    'messaging.event_publish_failed',
                    extra={
                        'event_id': str(row.event_id),
                        'event_type': row.event_type,
                        'attempts': row.attempts,
                    },
                )

    result = RelayResult(published=published, failed=failed, dead=dead)
    logger.info(
        'messaging.relay_finished',
        extra={'published': result.published, 'failed': result.failed, 'dead': result.dead},
    )
    return result


def requeue_dead_events(session: Session) -> int:
    """Replay: put dead events back in the queue with a fresh attempt budget; return how many."""
    with atomic(session):
        requeued = affected_rows(
            session.execute(
                update(OutboxEvent)
                .where(OutboxEvent.status == OutboxStatus.DEAD)
                .values(status=OutboxStatus.PENDING, attempts=0)
            )
        )
    logger.info('messaging.dead_events_requeued', extra={'requeued': requeued})
    return requeued


def _envelope(row: OutboxEvent) -> EventEnvelope:
    return EventEnvelope(
        event_id=row.event_id,
        event_type=row.event_type,
        version=row.version,
        aggregate_id=row.aggregate_id,
        occurred_at=row.occurred_at,
        payload=row.payload,
    )
