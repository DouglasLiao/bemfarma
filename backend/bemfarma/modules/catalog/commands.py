"""State-changing command handlers of the catalog context (lightweight CQRS)."""

import logging
import uuid
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet

from bemfarma.modules.catalog.dtos import PmcDTO, ProductDTO, ProductInput
from bemfarma.modules.catalog.exceptions import (
    DuplicateProductError,
    OverlappingPmcPeriodError,
    ProductNotFoundError,
)
from bemfarma.modules.catalog.mappers import to_pmc_dto, to_product_dto
from bemfarma.modules.catalog.models import PmcEntry, Product
from bemfarma.modules.catalog.policies import normalize_product, validate_pmc

logger = logging.getLogger(__name__)


def create_product(*, product: ProductInput) -> ProductDTO:
    fields = normalize_product(product)
    try:
        with transaction.atomic():
            created = Product.objects.create(**fields)
    except IntegrityError as error:
        raise DuplicateProductError('SKU code or EAN is already registered.') from error
    logger.info('catalog.product_created', extra={'product_id': str(created.id)})
    return to_product_dto(created)


def _overlapping_pmc_entries(
    product: Product, state: str, effective_from: date, effective_to: date | None
) -> QuerySet[PmcEntry]:
    """Entries for the same product and state whose half-open period `[from, to)` overlaps the new one."""
    entries = PmcEntry.objects.filter(product=product, state=state).filter(
        Q(effective_to__isnull=True) | Q(effective_to__gt=effective_from)
    )
    if effective_to is not None:
        entries = entries.filter(effective_from__lt=effective_to)
    return entries


def record_pmc(
    *,
    product_id: uuid.UUID,
    state: str,
    max_price_cents: int,
    source: str,
    effective_from: date,
    effective_to: date | None = None,
) -> PmcDTO:
    """Record a PMC for one product and state; periods for the same pair must not overlap."""
    normalized_state = validate_pmc(
        state=state,
        max_price_cents=max_price_cents,
        source=source,
        effective_from=effective_from,
        effective_to=effective_to,
    )
    with transaction.atomic():
        product = Product.objects.select_for_update().filter(id=product_id).first()
        if product is None:
            raise ProductNotFoundError(product_id)
        if _overlapping_pmc_entries(product, normalized_state, effective_from, effective_to).exists():
            raise OverlappingPmcPeriodError(
                f'PMC period overlaps an existing entry for product {product_id} in {normalized_state}.'
            )
        entry = PmcEntry.objects.create(
            product=product,
            state=normalized_state,
            max_price_cents=max_price_cents,
            source=source.strip(),
            effective_from=effective_from,
            effective_to=effective_to,
        )
    logger.info(
        'catalog.pmc_recorded',
        extra={'product_id': str(product_id), 'state': normalized_state, 'pmc_id': str(entry.id)},
    )
    return to_pmc_dto(entry)
