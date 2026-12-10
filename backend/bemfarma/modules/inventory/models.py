"""Private persistence models of the inventory context.

Models stay private to this module and live in the `inventory` PostgreSQL schema.
Other contexts reference them only through UUID soft links (ADR 0013).
"""

import uuid

from django.db import models


def schema_table(table: str) -> str:
    """Return a db_table value that PostgreSQL resolves inside the inventory schema."""
    return f'inventory"."{table}'


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class StockItem(TimestampedModel):
    """Physical stock of one SKU batch with its own expiry date."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sku_id = models.UUIDField(help_text='Soft link to the catalog product (no physical foreign key).')
    batch_code = models.CharField(max_length=64)
    expires_at = models.DateField()
    quantity_on_hand = models.PositiveIntegerField()
    quantity_reserved = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = schema_table('stock_item')
        constraints = [
            models.UniqueConstraint(
                fields=['sku_id', 'batch_code'], name='inventory_stock_item_sku_batch_uq'
            ),
            models.CheckConstraint(
                condition=models.Q(quantity_reserved__lte=models.F('quantity_on_hand')),
                name='inventory_stock_item_reserved_lte_on_hand',
            ),
        ]
        indexes = [
            models.Index(fields=['sku_id', 'expires_at', 'id'], name='inv_stock_item_fefo_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.sku_id}:{self.batch_code}'


class ReservationStatus(models.TextChoices):
    ACTIVE = 'ACTIVE'
    CONSUMED = 'CONSUMED'
    EXPIRED = 'EXPIRED'
    RELEASED = 'RELEASED'


class Reservation(TimestampedModel):
    """Stock held for one order until it is consumed, released, or expires."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_id = models.UUIDField(help_text='Soft link to the ordering context (no physical foreign key).')
    status = models.CharField(
        max_length=16, choices=ReservationStatus.choices, default=ReservationStatus.ACTIVE
    )
    expires_at = models.DateTimeField()

    class Meta:
        db_table = schema_table('reservation')
        indexes = [
            models.Index(fields=['status', 'expires_at'], name='inv_reservation_exp_idx'),
            models.Index(fields=['order_id'], name='inv_reservation_order_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.id}:{self.status}'


class ReservationAllocation(models.Model):
    """Quantity of one batch held by a reservation."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name='allocations')
    stock_item = models.ForeignKey(StockItem, on_delete=models.PROTECT, related_name='allocations')
    sku_id = models.UUIDField()
    quantity = models.PositiveIntegerField()

    class Meta:
        db_table = schema_table('reservation_allocation')
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name='inventory_allocation_quantity_positive'
            ),
            models.UniqueConstraint(
                fields=['reservation', 'stock_item'], name='inventory_allocation_reservation_batch_uq'
            ),
        ]

    def __str__(self) -> str:
        return f'{self.reservation_id}:{self.stock_item_id}x{self.quantity}'
