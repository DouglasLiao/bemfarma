"""Celery tasks of the inventory context."""

from celery import shared_task

from bemfarma.modules.inventory.commands import expire_reservations
from bemfarma.modules.inventory.constants import (
    TRANSIENT_RETRY_ATTEMPTS,
    TRANSIENT_RETRY_BASE_DELAY_SECONDS,
)
from bemfarma.platform.database import get_session_factory, run_with_transient_retry


@shared_task(name='inventory.expire_reservations')
def expire_reservations_task() -> int:
    """Release stock held by reservations whose TTL elapsed (scheduled by Celery beat).

    Deadlocks and serialization failures are retried a bounded number of times (handoff
    section 5); re-running is safe because already expired reservations are no longer claimed.
    """
    with get_session_factory()() as session:
        return run_with_transient_retry(
            lambda: expire_reservations(session),
            session=session,
            attempts=TRANSIENT_RETRY_ATTEMPTS,
            base_delay_seconds=TRANSIENT_RETRY_BASE_DELAY_SECONDS,
        )
