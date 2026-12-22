import threading
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from bemfarma.platform.database import SessionFactory, atomic
from bemfarma.platform.messaging.constants import (
    RELAY_ADVISORY_LOCK_KEY,
    RELAY_RETRY_BASE_SECONDS,
    RELAY_RETRY_MAX_SECONDS,
    OutboxStatus,
)
from bemfarma.platform.messaging.exceptions import OutboxOutsideTransactionError
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.messaging.outbox import record_event
from bemfarma.platform.messaging.relay import relay_outbox, requeue_dead_events, retry_delay
from bemfarma.platform.messaging.tests.constants import BROKER_FAILURE, LOCK_WAIT_SECONDS
from bemfarma.platform.messaging.tests.factories import domain_event
from bemfarma.platform.messaging.tests.fakes import RecordingPublisher
from bemfarma.platform.persistence import utc_now


def record(session: Session, aggregate_id: uuid.UUID | None = None) -> uuid.UUID:
    with atomic(session):
        return record_event(session, domain_event(aggregate_id))


def outbox_count(session: Session) -> int:
    with atomic(session):
        return session.scalar(select(func.count()).select_from(OutboxEvent)) or 0


def outbox_row(session: Session, event_id: uuid.UUID) -> OutboxEvent:
    with atomic(session):
        return session.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.event_id == event_id)
            .execution_options(populate_existing=True)
        ).one()


def end_backoff(session: Session) -> None:
    """Let time pass: every pending event becomes due."""
    with atomic(session):
        session.execute(
            update(OutboxEvent)
            .where(OutboxEvent.status == OutboxStatus.PENDING)
            .values(next_attempt_at=utc_now() - timedelta(seconds=1))
        )


def test_relay_publishes_pending_events_in_outbox_order(session: Session) -> None:
    first = record(session)
    second = record(session)
    publisher = RecordingPublisher()

    result = relay_outbox(session, publisher)

    assert (result.published, result.failed, result.dead) == (2, 0, 0)
    assert [envelope.event_id for envelope in publisher.published] == [first, second]
    with atomic(session):
        assert set(session.scalars(select(OutboxEvent.status))) == {OutboxStatus.PUBLISHED}
    assert relay_outbox(session, publisher).published == 0


def test_failed_publication_is_retried_after_backoff_then_marked_dead_and_can_be_requeued(
    session: Session,
) -> None:
    event_id = record(session)
    failing = RecordingPublisher(failure=BROKER_FAILURE)

    assert relay_outbox(session, failing, max_attempts=2).failed == 1
    end_backoff(session)
    assert relay_outbox(session, failing, max_attempts=2).dead == 1
    row = outbox_row(session, event_id)
    assert (row.status, row.attempts, row.last_error) == (OutboxStatus.DEAD, 2, BROKER_FAILURE)
    assert relay_outbox(session, failing, max_attempts=2).dead == 0

    assert requeue_dead_events(session) == 1
    assert relay_outbox(session, RecordingPublisher()).published == 1


def test_a_failed_publication_waits_for_its_backoff(session: Session) -> None:
    event_id = record(session)
    failing = RecordingPublisher(failure=BROKER_FAILURE)
    before = utc_now()

    assert relay_outbox(session, failing).failed == 1
    after = utc_now()
    row = outbox_row(session, event_id)
    assert (row.status, row.attempts) == (OutboxStatus.PENDING, 1)
    assert before + retry_delay(1) <= row.next_attempt_at <= after + retry_delay(1)

    assert relay_outbox(session, failing).failed == 0
    assert failing.attempted == [event_id]
    assert outbox_row(session, event_id).attempts == 1


def test_retry_delay_doubles_up_to_the_cap() -> None:
    base = timedelta(seconds=RELAY_RETRY_BASE_SECONDS)

    assert [retry_delay(attempts) for attempts in (1, 2, 3)] == [base, base * 2, base * 4]
    assert retry_delay(1_000) == timedelta(seconds=RELAY_RETRY_MAX_SECONDS)


def test_a_failure_holds_back_later_events_of_the_same_aggregate(session: Session) -> None:
    stuck, flowing = uuid.uuid4(), uuid.uuid4()
    stuck_first = record(session, stuck)
    flowing_first = record(session, flowing)
    stuck_second = record(session, stuck)
    flowing_second = record(session, flowing)
    publisher = RecordingPublisher(failing={stuck_first: BROKER_FAILURE})

    result = relay_outbox(session, publisher)

    assert (result.published, result.failed, result.held_back) == (2, 1, 1)
    assert [envelope.event_id for envelope in publisher.published] == [flowing_first, flowing_second]
    assert stuck_second not in publisher.attempted
    held_back = outbox_row(session, stuck_second)
    assert (held_back.status, held_back.attempts) == (OutboxStatus.PENDING, 0)

    retrying = RecordingPublisher()
    assert relay_outbox(session, retrying).published == 0, 'waits behind the backoff of stuck_first'
    end_backoff(session)
    assert relay_outbox(session, retrying).published == 2
    assert [envelope.event_id for envelope in retrying.published] == [stuck_first, stuck_second]


def test_no_transaction_is_open_while_publishing(session: Session) -> None:
    aggregate_id = uuid.uuid4()
    record(session, aggregate_id)
    record(session, aggregate_id)
    publisher = RecordingPublisher(probe=session)

    assert relay_outbox(session, publisher).published == 2

    assert publisher.transaction_open == [False, False]


def test_events_cannot_be_recorded_outside_a_transaction(session: Session) -> None:
    with pytest.raises(OutboxOutsideTransactionError):
        record_event(session, domain_event())


def test_events_vanish_with_a_rolled_back_transaction(session: Session) -> None:
    with pytest.raises(RuntimeError), atomic(session):
        record_event(session, domain_event())
        raise RuntimeError

    assert outbox_count(session) == 0


@pytest.mark.concurrency
def test_only_one_relay_runs_at_a_time(committed_sessions: SessionFactory) -> None:
    with committed_sessions() as session:
        record(session)
    lock_held = threading.Event()
    release = threading.Event()

    def hold_relay_lock() -> None:
        with committed_sessions() as holder, atomic(holder):
            holder.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': RELAY_ADVISORY_LOCK_KEY})
            lock_held.set()
            release.wait(timeout=LOCK_WAIT_SECONDS)

    holder = threading.Thread(target=hold_relay_lock)
    holder.start()
    try:
        assert lock_held.wait(timeout=LOCK_WAIT_SECONDS)
        with committed_sessions() as session:
            assert relay_outbox(session, RecordingPublisher()).skipped
    finally:
        release.set()
        holder.join()
    with committed_sessions() as session:
        assert relay_outbox(session, RecordingPublisher()).published == 1


@pytest.mark.concurrency
def test_relay_releases_its_lock_after_a_run(committed_sessions: SessionFactory) -> None:
    with committed_sessions() as session:
        record(session)
        assert relay_outbox(session, RecordingPublisher()).published == 1

    with committed_sessions() as other, atomic(other):
        assert other.execute(
            text('SELECT pg_try_advisory_xact_lock(:key)'), {'key': RELAY_ADVISORY_LOCK_KEY}
        ).scalar_one()
