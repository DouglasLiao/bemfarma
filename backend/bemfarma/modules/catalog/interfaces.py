"""Contracts that the catalog HTTP adapter depends on (dependency inversion)."""

import uuid
from typing import Protocol

from bemfarma.modules.catalog.dtos import ProductDTO, ProductPage


class CatalogQueryService(Protocol):
    def list_active_products(self, *, limit: int, offset: int) -> ProductPage: ...

    def get_product(self, *, product_id: uuid.UUID) -> ProductDTO: ...
