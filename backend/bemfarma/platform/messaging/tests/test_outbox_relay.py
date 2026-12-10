import threading

import pytest
from django.db import connection, connections, transaction

from bemfarma.platform.messaging.constants import RELAY_ADVISORY_LOCK_KEY, OutboxStatus
from bemfarma.platform.messaging.exceptions import OutboxOutsideTransactionError
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.messaging.outbox import record_event
from bemfarma.platform.messaging.relay import relay_outbox, requeue_dead_events
from bemfarma.platform.messaging.tests.constants import BROKER_FAILURE
from bemfarma.platform.messaging.tests.factories import domain_event
from bemfarma.platform.messaging.tests.fakes import RecordingPublisher


@pytest.mark.django_db
def test_relay_publishes_pending_events_in_outbox_order() -> None:
    first = record_event(domain_event())
    second = record_event(domain_event())
    publisher = RecordingPublisher()

    result = relay_outbox(publisher)

    assert (result.published, result.failed, result.dead) == (2, 0, 0)
    assert [envelope.event_id for envelope in publisher.published] == [first, second]
    assert set(OutboxEvent.objects.values_list('status', flat=True)) == {OutboxStatus.PUBLISHED}
    assert relay_outbox(publisher).published == 0


@pytest.mark.django_db
def test_failed_publication_is_retried_then_marked_dead_and_can_be_requeued() -> None:
    event_id = record_event(domain_event())
    failing = RecordingPublisher(failure=BROKER_FAILURE)

    assert relay_outbox(failing, max_attempts=2).failed == 1
    assert relay_outbox(failing, max_attempts=2).dead == 1
    row = OutboxEvent.objects.get(event_id=event_id)
    assert (row.status, row.attempts, row.last_error) == (OutboxStatus.DEAD, 2, BROKER_FAILURE)
    assert relay_outbox(failing, max_attempts=2).dead == 0

    assert requeue_dead_events() == 1
    assert relay_outbox(RecordingPublisher()).published == 1


@pytest.mark.django_db(transaction=True)
def test_events_cannot_be_recorded_outside_a_transaction() -> None:
    with pytest.raises(OutboxOutsideTransactionError):
        record_event(domain_event())


@pytest.mark.django_db(transaction=True)
def test_events_vanish_with_a_rolled_back_transaction() -> None:
    with pytest.raises(RuntimeError), transaction.atomic():
        record_event(domain_event())
        raise RuntimeError

    assert not OutboxEvent.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_only_one_relay_runs_at_a_time() -> None:
    with transaction.atomic():
        record_event(domain_event())
    lock_held = threading.Event()
    release = threading.Event()

    def hold_relay_lock() -> None:
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [RELAY_ADVISORY_LOCK_KEY])
                lock_held.set()
                release.wait(timeout=10)
        finally:
            connections.close_all()

    holder = threading.Thread(target=hold_relay_lock)
    holder.start()
    try:
        assert lock_held.wait(timeout=10)
        assert relay_outbox(RecordingPublisher()).skipped
    finally:
        release.set()
        holder.join()
    assert relay_outbox(RecordingPublisher()).published == 1
