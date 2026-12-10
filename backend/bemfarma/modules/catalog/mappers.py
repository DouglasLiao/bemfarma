"""Conversion from private models to public DTOs."""

from bemfarma.modules.catalog.dtos import PmcDTO, ProductDTO
from bemfarma.modules.catalog.models import PmcEntry, Product
from bemfarma.shared.money import Money


def to_product_dto(product: Product) -> ProductDTO:
    return ProductDTO(
        id=product.id,
        sku_code=product.sku_code,
        name=product.name,
        active_ingredient=product.active_ingredient,
        concentration=product.concentration,
        presentation=product.presentation,
        manufacturer=product.manufacturer,
        anvisa_registration=product.anvisa_registration,
        ean=product.ean,
        label_classification=product.label_classification,
        product_type=product.product_type,
        continuous_use=product.continuous_use,
        is_active=product.is_active,
    )


def to_pmc_dto(entry: PmcEntry) -> PmcDTO:
    return PmcDTO(
        product_id=entry.product_id,
        state=entry.state,
        max_price=Money(entry.max_price_cents),
        source=entry.source,
        effective_from=entry.effective_from,
        effective_to=entry.effective_to,
    )
