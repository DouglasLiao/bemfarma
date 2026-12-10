"""Celery tasks of the inventory context."""

from celery import shared_task

from bemfarma.modules.inventory.commands import expire_reservations
from bemfarma.platform.database import get_session_factory


@shared_task(name='inventory.expire_reservations')
def expire_reservations_task() -> int:
    """Release stock held by reservations whose TTL elapsed (scheduled by Celery beat)."""
    with get_session_factory()() as session:
        return expire_reservations(session)
