"""Public API of the inventory context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or open query objects.
"""

from bemfarma.modules.inventory.commands import (
    adjust_stock,
    consume_reservation,
    expire_reservations,
    receive_stock,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.constants import AdjustmentReason, StockMovementKind
from bemfarma.modules.inventory.dtos import (
    AllocationDTO,
    ReservationDTO,
    ReservationRequestLine,
    SkuAvailabilityDTO,
    StockAdjustmentInput,
    StockBatchDTO,
    StockBatchPage,
    StockMovementDTO,
    StockReceiptInput,
)
from bemfarma.modules.inventory.exceptions import (
    AdjustmentBelowReservedError,
    ConcurrentStockChangeError,
    DuplicateStockMovementError,
    InsufficientStockError,
    InvalidReservationRequestError,
    InvalidStockAdjustmentError,
    InvalidStockReceiptError,
    InventoryError,
    ReservationExpiredError,
    ReservationNotActiveError,
    ReservationNotFoundError,
    StockItemNotFoundError,
)
from bemfarma.modules.inventory.queries import (
    get_available_quantity,
    get_sku_availability,
    list_batches,
    list_movements,
)

__all__ = [
    'AdjustmentBelowReservedError',
    'AdjustmentReason',
    'AllocationDTO',
    'ConcurrentStockChangeError',
    'DuplicateStockMovementError',
    'InsufficientStockError',
    'InvalidReservationRequestError',
    'InvalidStockAdjustmentError',
    'InvalidStockReceiptError',
    'InventoryError',
    'ReservationDTO',
    'ReservationExpiredError',
    'ReservationNotActiveError',
    'ReservationNotFoundError',
    'ReservationRequestLine',
    'SkuAvailabilityDTO',
    'StockAdjustmentInput',
    'StockBatchDTO',
    'StockBatchPage',
    'StockItemNotFoundError',
    'StockMovementDTO',
    'StockMovementKind',
    'StockReceiptInput',
    'adjust_stock',
    'consume_reservation',
    'expire_reservations',
    'get_available_quantity',
    'get_sku_availability',
    'list_batches',
    'list_movements',
    'receive_stock',
    'release_reservation',
    'reserve',
]
