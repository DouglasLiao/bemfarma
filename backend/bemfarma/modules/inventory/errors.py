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
