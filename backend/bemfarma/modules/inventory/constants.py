"""Constants of the inventory context."""

from enum import StrEnum

DEFAULT_EXPIRATION_BATCH_SIZE = 100

# Versioned domain events published through the outbox (topic `bemfarma.<event_type>.v<version>`).
EVENT_VERSION = 1
EVENT_RESERVATION_CREATED = 'inventory.reservation_created'
EVENT_RESERVATION_RELEASED = 'inventory.reservation_released'
EVENT_RESERVATION_CONSUMED = 'inventory.reservation_consumed'
EVENT_RESERVATION_EXPIRED = 'inventory.reservation_expired'
EVENT_STOCK_RECEIVED = 'inventory.stock_received'
EVENT_STOCK_ADJUSTED = 'inventory.stock_adjusted'
PUBLISHED_EVENTS = (
    (EVENT_RESERVATION_CREATED, EVENT_VERSION),
    (EVENT_RESERVATION_RELEASED, EVENT_VERSION),
    (EVENT_RESERVATION_CONSUMED, EVENT_VERSION),
    (EVENT_RESERVATION_EXPIRED, EVENT_VERSION),
    (EVENT_STOCK_RECEIVED, EVENT_VERSION),
    (EVENT_STOCK_ADJUSTED, EVENT_VERSION),
)

SCHEMA = 'inventory'

BATCH_CODE_MAX_LENGTH = 64
MOVEMENT_NOTE_MAX_LENGTH = 500
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# Bounded retry for transient PostgreSQL errors (deadlock, serialization failure); handoff section 5.
TRANSIENT_RETRY_ATTEMPTS = 3
TRANSIENT_RETRY_BASE_DELAY_SECONDS = 0.05


class ReservationStatus(StrEnum):
    ACTIVE = 'ACTIVE'
    CONSUMED = 'CONSUMED'
    EXPIRED = 'EXPIRED'
    RELEASED = 'RELEASED'


class StockMovementKind(StrEnum):
    """Why on-hand stock changed. Every change to `quantity_on_hand` records one movement."""

    RECEIPT = 'RECEIPT'
    ADJUSTMENT = 'ADJUSTMENT'
    CONSUMPTION = 'CONSUMPTION'
    RETURN = 'RETURN'


class AdjustmentReason(StrEnum):
    """Reasons an owner may give for a manual adjustment."""

    LOSS = 'LOSS'
    DAMAGE = 'DAMAGE'
    COUNT = 'COUNT'
