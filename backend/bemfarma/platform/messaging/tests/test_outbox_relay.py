import threading
import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from bemfarma.platform.database import SessionFactory, atomic
from bemfarma.platform.messaging.constants import RELAY_ADVISORY_LOCK_KEY, OutboxStatus
from bemfarma.platform.messaging.exceptions import OutboxOutsideTransactionError
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.messaging.outbox import record_event
from bemfarma.platform.messaging.relay import relay_outbox, requeue_dead_events
from bemfarma.platform.messaging.tests.constants import BROKER_FAILURE, LOCK_WAIT_SECONDS
from bemfarma.platform.messaging.tests.factories import domain_event
from bemfarma.platform.messaging.tests.fakes import RecordingPublisher


def record(session: Session) -> uuid.UUID:
    with atomic(session):
        return record_event(session, domain_event())


def outbox_count(session: Session) -> int:
    with atomic(session):
        return session.scalar(select(func.count()).select_from(OutboxEvent)) or 0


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


def test_failed_publication_is_retried_then_marked_dead_and_can_be_requeued(session: Session) -> None:
    event_id = record(session)
    failing = RecordingPublisher(failure=BROKER_FAILURE)

    assert relay_outbox(session, failing, max_attempts=2).failed == 1
    assert relay_outbox(session, failing, max_attempts=2).dead == 1
    with atomic(session):
        row = session.scalars(select(OutboxEvent).where(OutboxEvent.event_id == event_id)).one()
    assert (row.status, row.attempts, row.last_error) == (OutboxStatus.DEAD, 2, BROKER_FAILURE)
    assert relay_outbox(session, failing, max_attempts=2).dead == 0

    assert requeue_dead_events(session) == 1
    assert relay_outbox(session, RecordingPublisher()).published == 1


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
