"""Celery tasks of the inventory context."""

from celery import shared_task

from bemfarma.modules.inventory.commands import expire_reservations


@shared_task(name='inventory.expire_reservations')
def expire_reservations_task() -> int:
    """Release stock held by reservations whose TTL elapsed (scheduled by Celery beat)."""
    return expire_reservations()
