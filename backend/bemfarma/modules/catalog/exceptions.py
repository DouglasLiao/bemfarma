"""Explicit domain errors of the catalog context, translated at the HTTP boundary."""

import uuid


class CatalogError(Exception):
    code = 'error.catalog'


class InvalidProductError(CatalogError):
    code = 'error.catalog_invalid_product'


class DuplicateProductError(CatalogError):
    code = 'error.catalog_duplicate_product'


class ProductNotFoundError(CatalogError):
    code = 'error.catalog_product_not_found'

    def __init__(self, product_id: uuid.UUID) -> None:
        self.product_id = product_id
        super().__init__(f'Product {product_id} does not exist.')


class InvalidPmcError(CatalogError):
    code = 'error.catalog_invalid_pmc'


class OverlappingPmcPeriodError(CatalogError):
    code = 'error.catalog_overlapping_pmc_period'
