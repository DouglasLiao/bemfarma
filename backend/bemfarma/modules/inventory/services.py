"""Public API of the inventory context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or lazy QuerySets.
"""

from bemfarma.modules.inventory.commands import (
    consume_reservation,
    expire_reservations,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.dtos import AllocationDTO, ReservationDTO, ReservationRequestLine
from bemfarma.modules.inventory.exceptions import (
    ConcurrentStockChangeError,
    InsufficientStockError,
    InvalidReservationRequestError,
    InventoryError,
    ReservationExpiredError,
    ReservationNotActiveError,
    ReservationNotFoundError,
)
from bemfarma.modules.inventory.queries import get_available_quantity

__all__ = [
    'AllocationDTO',
    'ConcurrentStockChangeError',
    'InsufficientStockError',
    'InvalidReservationRequestError',
    'InventoryError',
    'ReservationDTO',
    'ReservationExpiredError',
    'ReservationNotActiveError',
    'ReservationNotFoundError',
    'ReservationRequestLine',
    'consume_reservation',
    'expire_reservations',
    'get_available_quantity',
    'release_reservation',
    'reserve',
]
