"""Wiring: concrete implementations behind the catalog interfaces."""

import uuid

from sqlalchemy.orm import Session

from bemfarma.modules.catalog import queries
from bemfarma.modules.catalog.dtos import ProductDTO, ProductPage
from bemfarma.modules.catalog.interfaces import CatalogQueryService


class OrmCatalogQueryService:
    """Catalog reads backed by the context's own PostgreSQL schema."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def list_active_products(self, *, limit: int, offset: int) -> ProductPage:
        return queries.list_active_products(self.session, limit=limit, offset=offset)

    def get_product(self, *, product_id: uuid.UUID) -> ProductDTO:
        return queries.get_product(self.session, product_id=product_id)


def get_catalog_query_service(session: Session) -> CatalogQueryService:
    return OrmCatalogQueryService(session)
