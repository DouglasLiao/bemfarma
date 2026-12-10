"""Response serialization of the catalog HTTP adapter."""

import uuid

from pydantic import BaseModel, ConfigDict


class ProductSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku_code: str
    name: str
    active_ingredient: str
    concentration: str
    presentation: str
    manufacturer: str
    anvisa_registration: str
    ean: str
    label_classification: str
    product_type: str
    continuous_use: bool


class ProductPageSchema(BaseModel):
    count: int
    limit: int
    offset: int
    results: list[ProductSchema]
