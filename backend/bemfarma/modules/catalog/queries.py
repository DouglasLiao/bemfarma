"""Side-effect-free query handlers of the catalog context, returning DTOs."""

import uuid
from datetime import date

from django.db.models import Q

from bemfarma.modules.catalog.constants import MAX_PAGE_SIZE
from bemfarma.modules.catalog.dtos import PmcDTO, ProductDTO, ProductPage
from bemfarma.modules.catalog.exceptions import ProductNotFoundError
from bemfarma.modules.catalog.mappers import to_pmc_dto, to_product_dto
from bemfarma.modules.catalog.models import PmcEntry, Product


def get_product(*, product_id: uuid.UUID, active_only: bool = True) -> ProductDTO:
    products = Product.objects.filter(id=product_id)
    if active_only:
        products = products.filter(is_active=True)
    product = products.first()
    if product is None:
        raise ProductNotFoundError(product_id)
    return to_product_dto(product)


def list_active_products(*, limit: int, offset: int) -> ProductPage:
    bounded_limit = max(1, min(limit, MAX_PAGE_SIZE))
    bounded_offset = max(0, offset)
    products = Product.objects.filter(is_active=True).order_by('name', 'id')
    items = tuple(
        to_product_dto(product) for product in products[bounded_offset : bounded_offset + bounded_limit]
    )
    return ProductPage(items=items, total=products.count(), limit=bounded_limit, offset=bounded_offset)


def get_applicable_pmc(*, product_id: uuid.UUID, state: str, on_date: date) -> PmcDTO | None:
    """Return the PMC in force for the product and state on `on_date`, or None if none applies."""
    entry = (
        PmcEntry.objects.filter(
            product_id=product_id, state=state.strip().upper(), effective_from__lte=on_date
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=on_date))
        .order_by('-effective_from')
        .first()
    )
    return to_pmc_dto(entry) if entry is not None else None
