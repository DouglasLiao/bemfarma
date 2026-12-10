"""Pure validation rules of the catalog context."""

from dataclasses import asdict
from datetime import date

from bemfarma.modules.catalog.constants import (
    REQUIRED_PRODUCT_TEXT_FIELDS,
    LabelClassification,
    ProductType,
)
from bemfarma.modules.catalog.dtos import ProductInput
from bemfarma.modules.catalog.errors import InvalidPmcError, InvalidProductError
from bemfarma.shared.brazil import BrazilianState, is_valid_ean13


def normalize_product(product: ProductInput) -> dict[str, str | bool]:
    """Return trimmed, validated product fields ready to persist, or raise InvalidProductError."""
    fields: dict[str, str | bool] = {
        name: value.strip() if isinstance(value, str) else value for name, value in asdict(product).items()
    }
    fields['sku_code'] = str(fields['sku_code']).upper()
    fields['label_classification'] = str(fields['label_classification']).upper()
    fields['product_type'] = str(fields['product_type']).upper()
    missing = [name for name in REQUIRED_PRODUCT_TEXT_FIELDS if not fields[name]]
    if missing:
        raise InvalidProductError(f'Missing product fields: {", ".join(missing)}.')
    if not is_valid_ean13(str(fields['ean'])):
        raise InvalidProductError('EAN must be a valid 13-digit code.')
    if fields['label_classification'] not in LabelClassification.values:
        raise InvalidProductError(f'Unknown label classification: {fields["label_classification"]!r}.')
    if fields['product_type'] not in ProductType.values:
        raise InvalidProductError(f'Unknown product type: {fields["product_type"]!r}.')
    return fields


def validate_pmc(
    *, state: str, max_price_cents: int, source: str, effective_from: date, effective_to: date | None
) -> str:
    """Validate a PMC entry and return the normalized state (UF)."""
    normalized_state = state.strip().upper()
    if normalized_state not in BrazilianState.values:
        raise InvalidPmcError(f'Unknown state (UF): {state!r}.')
    if isinstance(max_price_cents, bool) or max_price_cents <= 0:
        raise InvalidPmcError('PMC must be a positive amount of cents.')
    if not source.strip():
        raise InvalidPmcError('PMC entries must name their data source.')
    if effective_to is not None and effective_to <= effective_from:
        raise InvalidPmcError('effective_to must be after effective_from.')
    return normalized_state


def periods_overlap(
    first_from: date, first_to: date | None, second_from: date, second_to: date | None
) -> bool:
    """Whether two half-open periods `[from, to)` overlap; `None` means open-ended."""
    first_starts_before_second_ends = second_to is None or first_from < second_to
    second_starts_before_first_ends = first_to is None or second_from < first_to
    return first_starts_before_second_ends and second_starts_before_first_ends
