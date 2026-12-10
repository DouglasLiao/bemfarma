"""Wiring: concrete implementations behind the catalog interfaces."""

import uuid

from bemfarma.modules.catalog import queries
from bemfarma.modules.catalog.dtos import ProductDTO, ProductPage
from bemfarma.modules.catalog.interfaces import CatalogQueryService


class OrmCatalogQueryService:
    """Catalog reads backed by the context's own PostgreSQL schema."""

    def list_active_products(self, *, limit: int, offset: int) -> ProductPage:
        return queries.list_active_products(limit=limit, offset=offset)

    def get_product(self, *, product_id: uuid.UUID) -> ProductDTO:
        return queries.get_product(product_id=product_id)


def get_catalog_query_service() -> CatalogQueryService:
    return OrmCatalogQueryService()
