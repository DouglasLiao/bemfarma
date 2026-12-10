"""Public API of the inventory context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or lazy QuerySets.
"""

from bemfarma.modules.inventory.commands import reserve
from bemfarma.modules.inventory.dtos import AllocationDTO, ReservationDTO, ReservationRequestLine
from bemfarma.modules.inventory.errors import (
    ConcurrentStockChangeError,
    InsufficientStockError,
    InvalidReservationRequestError,
    InventoryError,
)
from bemfarma.modules.inventory.queries import get_available_quantity

__all__ = [
    'AllocationDTO',
    'ConcurrentStockChangeError',
    'InsufficientStockError',
    'InvalidReservationRequestError',
    'InventoryError',
    'ReservationDTO',
    'ReservationRequestLine',
    'get_available_quantity',
    'reserve',
]
