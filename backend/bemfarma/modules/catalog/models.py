"""Private persistence models of the catalog context.

Tables live in the `catalog` PostgreSQL schema. Other contexts reference products only
through UUID soft links (ADR 0013); inventory's `sku_id` is a product id.
"""

import uuid

from django.db import models

from bemfarma.modules.catalog.constants import LabelClassification, ProductType
from bemfarma.shared.brazil import BrazilianState


def schema_table(table: str) -> str:
    """Return a db_table value that PostgreSQL resolves inside the catalog schema."""
    return f'catalog"."{table}'


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sku_code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=200)
    active_ingredient = models.CharField(max_length=200)
    concentration = models.CharField(max_length=100)
    presentation = models.CharField(max_length=200)
    manufacturer = models.CharField(max_length=200)
    anvisa_registration = models.CharField(max_length=32)
    ean = models.CharField(max_length=13, unique=True)
    label_classification = models.CharField(max_length=8, choices=LabelClassification.choices)
    product_type = models.CharField(max_length=16, choices=ProductType.choices)
    continuous_use = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = schema_table('product')
        indexes = [models.Index(fields=['is_active', 'name', 'id'], name='catalog_product_listing_idx')]

    def __str__(self) -> str:
        return self.sku_code


class PmcEntry(models.Model):
    """Maximum consumer price (PMC) for one product in one state over an effective period.

    Periods are half-open: `effective_from <= date < effective_to`; an empty `effective_to`
    means open-ended. Study data must name its source.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='pmc_entries')
    state = models.CharField(max_length=2, choices=BrazilianState.choices)
    max_price_cents = models.PositiveIntegerField()
    source = models.CharField(max_length=200)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = schema_table('pmc_entry')
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_price_cents__gt=0), name='catalog_pmc_price_positive'
            ),
            models.CheckConstraint(
                condition=models.Q(effective_to__isnull=True)
                | models.Q(effective_to__gt=models.F('effective_from')),
                name='catalog_pmc_period_valid',
            ),
        ]
        indexes = [
            models.Index(fields=['product', 'state', 'effective_from'], name='catalog_pmc_lookup_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.product_id}:{self.state}:{self.effective_from}'
