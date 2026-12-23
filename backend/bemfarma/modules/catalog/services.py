"""Public API of the catalog context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or open query objects.
"""

from bemfarma.modules.catalog.commands import create_product, record_pmc
from bemfarma.modules.catalog.constants import LabelClassification, ProductType
from bemfarma.modules.catalog.dtos import PmcDTO, ProductDTO, ProductInput, ProductPage
from bemfarma.modules.catalog.exceptions import (
    CatalogError,
    DuplicateProductError,
    InvalidPmcError,
    InvalidProductError,
    OverlappingPmcPeriodError,
    ProductNotFoundError,
)
from bemfarma.modules.catalog.queries import get_applicable_pmc, get_product, list_active_products

__all__ = [
    'CatalogError',
    'DuplicateProductError',
    'InvalidPmcError',
    'InvalidProductError',
    'LabelClassification',
    'OverlappingPmcPeriodError',
    'PmcDTO',
    'ProductDTO',
    'ProductInput',
    'ProductNotFoundError',
    'ProductPage',
    'ProductType',
    'create_product',
    'get_applicable_pmc',
    'get_product',
    'list_active_products',
    'record_pmc',
]
