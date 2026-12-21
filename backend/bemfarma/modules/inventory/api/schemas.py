"""Request validation and response serialization of the inventory HTTP adapter."""

import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from bemfarma.modules.inventory.constants import (
    BATCH_CODE_MAX_LENGTH,
    MOVEMENT_NOTE_MAX_LENGTH,
    AdjustmentReason,
)

BatchCode = Annotated[str, Field(min_length=1, max_length=BATCH_CODE_MAX_LENGTH)]
Note = Annotated[str, Field(max_length=MOVEMENT_NOTE_MAX_LENGTH)]


class StockReceiptSchema(BaseModel):
    sku_id: uuid.UUID
    batch_code: BatchCode
    expires_at: date
    quantity: Annotated[int, Field(gt=0)]
    idempotency_key: uuid.UUID
    note: Note = ''


class StockAdjustmentSchema(BaseModel):
    quantity_delta: int
    reason: AdjustmentReason
    idempotency_key: uuid.UUID
    note: Note = ''


class StockMovementSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    stock_item_id: uuid.UUID
    sku_id: uuid.UUID
    kind: str
    quantity_delta: int
    reason: str | None
    note: str
    actor_id: uuid.UUID | None
    created_at: datetime


class StockBatchSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku_id: uuid.UUID
    batch_code: str
    expires_at: date
    quantity_on_hand: int
    quantity_reserved: int


class StockBatchPageSchema(BaseModel):
    count: int
    limit: int
    offset: int
    results: list[StockBatchSchema]


class SkuAvailabilitySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sku_id: uuid.UUID
    minimum_expiry_date: date
    available: int
