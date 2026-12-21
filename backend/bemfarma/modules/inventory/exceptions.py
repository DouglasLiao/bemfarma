"""Explicit domain errors of the inventory context, translated at the HTTP boundary."""

import uuid


class InventoryError(Exception):
    code = 'error.inventory'


class InvalidReservationRequestError(InventoryError):
    code = 'error.inventory_invalid_reservation_request'


class InsufficientStockError(InventoryError):
    code = 'error.inventory_insufficient_stock'

    def __init__(self, sku_id: uuid.UUID, requested: int, available: int) -> None:
        self.sku_id = sku_id
        self.requested = requested
        self.available = available
        super().__init__(f'SKU {sku_id}: requested {requested}, available {available}.')


class ConcurrentStockChangeError(InventoryError):
    """The guarded update affected no row although the batch was locked; indicates a protocol bug."""

    code = 'error.inventory_concurrent_stock_change'


class ReservationNotFoundError(InventoryError):
    code = 'error.inventory_reservation_not_found'

    def __init__(self, reservation_id: uuid.UUID) -> None:
        self.reservation_id = reservation_id
        super().__init__(f'Reservation {reservation_id} does not exist.')


class ReservationNotActiveError(InventoryError):
    """The reservation already reached a terminal state and cannot transition again."""

    code = 'error.inventory_reservation_not_active'

    def __init__(self, reservation_id: uuid.UUID, status: str) -> None:
        self.reservation_id = reservation_id
        self.status = status
        super().__init__(f'Reservation {reservation_id} is {status}, not ACTIVE.')


class ReservationExpiredError(InventoryError):
    """The reservation's TTL elapsed; it can no longer be consumed and awaits expiration."""

    code = 'error.inventory_reservation_expired'

    def __init__(self, reservation_id: uuid.UUID) -> None:
        self.reservation_id = reservation_id
        super().__init__(f'Reservation {reservation_id} expired and cannot be consumed.')


class InvalidStockReceiptError(InventoryError):
    code = 'error.inventory_invalid_stock_receipt'


class InvalidStockAdjustmentError(InventoryError):
    code = 'error.inventory_invalid_stock_adjustment'


class StockItemNotFoundError(InventoryError):
    code = 'error.inventory_stock_item_not_found'

    def __init__(self, stock_item_id: uuid.UUID) -> None:
        self.stock_item_id = stock_item_id
        super().__init__(f'Stock item {stock_item_id} does not exist.')


class AdjustmentBelowReservedError(InventoryError):
    """The adjustment would leave fewer units on hand than are reserved (`reserved <= on_hand`)."""

    code = 'error.inventory_adjustment_below_reserved'


class DuplicateStockMovementError(InventoryError):
    """The idempotency key already moved stock with a different payload."""

    code = 'error.inventory_duplicate_stock_movement'
