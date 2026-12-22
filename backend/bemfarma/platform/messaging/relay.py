"""Outbox relay: publish committed events to Kafka, at least once, in outbox order."""

import logging
import uuid
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import Connection, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, aliased

from bemfarma.platform.database import affected_rows, atomic
from bemfarma.platform.messaging.constants import (
    DEFAULT_MAX_PUBLISH_ATTEMPTS,
    DEFAULT_RELAY_BATCH_SIZE,
    MAX_ERROR_LENGTH,
    RELAY_ADVISORY_LOCK_KEY,
    RELAY_RETRY_BASE_SECONDS,
    RELAY_RETRY_MAX_SECONDS,
    OutboxStatus,
)
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.messaging.ports import EventPublisher
from bemfarma.platform.persistence import utc_now

logger = logging.getLogger(__name__)

# Caps the exponent so a large attempt count cannot overflow before the delay cap applies.
_MAX_BACKOFF_EXPONENT = 30


@dataclass(frozen=True, slots=True)
class RelayResult:
    published: int = 0
    failed: int = 0
    dead: int = 0
    held_back: int = 0  # left pending, untried, behind an earlier failure of the same aggregate
    skipped: bool = False


@dataclass(frozen=True, slots=True)
class _ClaimedEvent:
    row_id: int
    attempts: int
    envelope: EventEnvelope


@dataclass(frozen=True, slots=True)
class _Outcome:
    claimed: _ClaimedEvent
    error: str | None  # None when the broker acknowledged the event


def relay_outbox(
    session: Session,
    publisher: EventPublisher,
    *,
    batch_size: int = DEFAULT_RELAY_BATCH_SIZE,
    max_attempts: int = DEFAULT_MAX_PUBLISH_ATTEMPTS,
) -> RelayResult:
    """Publish up to `batch_size` due events, oldest first, keeping each aggregate's order.

    A session-level advisory lock, held on a dedicated connection for the whole run, admits one
    relay at a time. The run has three steps: a short transaction claims the due rows, the
    publisher runs with no transaction open on `session`, and a second short transaction records
    the outcomes. Rows are marked published only after the broker acknowledged them; a crash in
    between republishes them, so consumers must deduplicate (inbox). A failed event waits an
    exponential backoff before its next attempt and goes dead after `max_attempts`, staying in
    the table for inspection and replay; while it waits, later events of its aggregate wait too.
    """
    with _relay_lock(session) as acquired:
        if not acquired:
            logger.info('messaging.relay_skipped_lock_held')
            return RelayResult(skipped=True)
        claimed = _claim_due_events(session, batch_size)
        if not claimed:
            return RelayResult()
        outcomes, held_back = _publish_in_aggregate_order(publisher, claimed)
        result = _record_outcomes(session, outcomes, max_attempts=max_attempts, held_back=held_back)
    logger.info(
        'messaging.relay_finished',
        extra={
            'published': result.published,
            'failed': result.failed,
            'dead': result.dead,
            'held_back': result.held_back,
        },
    )
    return result


def retry_delay(attempts: int) -> timedelta:
    """Backoff before the next publish of an event that has failed `attempts` times."""
    exponent = min(max(attempts - 1, 0), _MAX_BACKOFF_EXPONENT)
    return timedelta(seconds=min(RELAY_RETRY_BASE_SECONDS * 2**exponent, RELAY_RETRY_MAX_SECONDS))


@contextmanager
def _relay_lock(session: Session) -> Iterator[bool]:
    """Hold the relay's advisory lock on a connection of its own, outside any transaction.

    The lock must survive the gap between the claim and the outcome transactions, and the
    session returns its connection to the pool after each one, so a lock taken through the
    session would be released or leaked with that pooled connection. If the unlock fails, the
    connection is invalidated: closing it ends the server session, which releases the lock.
    """
    with session.get_bind().engine.connect() as connection:
        acquired = bool(
            connection.execute(
                text('SELECT pg_try_advisory_lock(:key)'), {'key': RELAY_ADVISORY_LOCK_KEY}
            ).scalar_one()
        )
        connection.commit()
        try:
            yield acquired
        finally:
            if acquired:
                _release_relay_lock(connection)


def _release_relay_lock(connection: Connection) -> None:
    try:
        connection.execute(text('SELECT pg_advisory_unlock(:key)'), {'key': RELAY_ADVISORY_LOCK_KEY})
        connection.commit()
    except SQLAlchemyError:
        logger.exception('messaging.relay_unlock_failed')
        connection.invalidate()


def _claim_due_events(session: Session, batch_size: int) -> list[_ClaimedEvent]:
    """Pending rows whose backoff has elapsed and that no waiting earlier row of their aggregate blocks."""
    now = utc_now()
    earlier = aliased(OutboxEvent)
    waiting_earlier_event = (
        select(earlier.id)
        .where(
            earlier.aggregate_id == OutboxEvent.aggregate_id,
            earlier.status == OutboxStatus.PENDING,
            earlier.id < OutboxEvent.id,
            earlier.next_attempt_at > now,
        )
        .exists()
    )
    with atomic(session):
        rows = session.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.status == OutboxStatus.PENDING,
                OutboxEvent.next_attempt_at <= now,
                ~waiting_earlier_event,
            )
            .order_by(OutboxEvent.id)
            .limit(batch_size)
            .execution_options(populate_existing=True)
        )
        return [_ClaimedEvent(row.id, row.attempts, _envelope(row)) for row in rows]


def _publish_in_aggregate_order(
    publisher: EventPublisher, claimed: list[_ClaimedEvent]
) -> tuple[list[_Outcome], int]:
    """Publish in rounds: round n sends the n-th claimed event of every aggregate still in play.

    An aggregate's next event is sent only after its previous one was acknowledged, so a failure
    never lets a later event of that aggregate overtake it. Return the outcomes and the number of
    events held back behind a failure, which stay pending without spending an attempt.
    """
    queues: dict[uuid.UUID, deque[_ClaimedEvent]] = {}
    for event in claimed:
        queues.setdefault(event.envelope.aggregate_id, deque()).append(event)
    outcomes: list[_Outcome] = []
    held_back = 0
    while queues:
        round_events = [queue.popleft() for queue in queues.values()]
        reports = {
            report.event_id: report
            for report in publisher.publish([event.envelope for event in round_events])
        }
        for event in round_events:
            report = reports.get(event.envelope.event_id)
            error = 'no delivery report' if report is None else report.error
            outcomes.append(_Outcome(event, error))
            if error is not None:
                held_back += len(queues.pop(event.envelope.aggregate_id))
        queues = {aggregate_id: queue for aggregate_id, queue in queues.items() if queue}
    return outcomes, held_back


def _record_outcomes(
    session: Session, outcomes: list[_Outcome], *, max_attempts: int, held_back: int
) -> RelayResult:
    now = utc_now()
    published = failed = dead = 0
    with atomic(session):
        for outcome in outcomes:
            attempts = outcome.claimed.attempts + 1
            event = outcome.claimed.envelope
            row = update(OutboxEvent).where(OutboxEvent.id == outcome.claimed.row_id)
            if outcome.error is None:
                session.execute(
                    row.values(
                        status=OutboxStatus.PUBLISHED, attempts=attempts, published_at=now, last_error=''
                    )
                )
                published += 1
                continue
            last_error = outcome.error[:MAX_ERROR_LENGTH]
            log_extra = {
                'event_id': str(event.event_id),
                'event_type': event.event_type,
                'attempts': attempts,
            }
            if attempts >= max_attempts:
                session.execute(
                    row.values(status=OutboxStatus.DEAD, attempts=attempts, last_error=last_error)
                )
                dead += 1
                logger.error('messaging.event_dead', extra=log_extra)
                continue
            session.execute(
                row.values(
                    attempts=attempts, last_error=last_error, next_attempt_at=now + retry_delay(attempts)
                )
            )
            failed += 1
            logger.warning('messaging.event_publish_failed', extra=log_extra)
    return RelayResult(published=published, failed=failed, dead=dead, held_back=held_back)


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
