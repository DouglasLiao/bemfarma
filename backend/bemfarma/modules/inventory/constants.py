"""Constants of the inventory context."""

from enum import StrEnum

DEFAULT_EXPIRATION_BATCH_SIZE = 100

# Versioned domain events published through the outbox (topic `bemfarma.<event_type>.v<version>`).
EVENT_VERSION = 1
EVENT_RESERVATION_CREATED = 'inventory.reservation_created'
EVENT_RESERVATION_RELEASED = 'inventory.reservation_released'
EVENT_RESERVATION_CONSUMED = 'inventory.reservation_consumed'
EVENT_RESERVATION_EXPIRED = 'inventory.reservation_expired'
PUBLISHED_EVENTS = (
    (EVENT_RESERVATION_CREATED, EVENT_VERSION),
    (EVENT_RESERVATION_RELEASED, EVENT_VERSION),
    (EVENT_RESERVATION_CONSUMED, EVENT_VERSION),
    (EVENT_RESERVATION_EXPIRED, EVENT_VERSION),
)

SCHEMA = 'inventory'


class ReservationStatus(StrEnum):
    ACTIVE = 'ACTIVE'
    CONSUMED = 'CONSUMED'
    EXPIRED = 'EXPIRED'
    RELEASED = 'RELEASED'
