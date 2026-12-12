"""Inventory routes (Phase 1, staff only): stock receipts, adjustments, batches, and availability.

Validate input, call the injected service, translate domain exceptions to HTTP. The service is a
skeleton for now: its commands and queries raise `NotImplementedError`, answered as 501.
"""

import logging
import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from bemfarma.modules.inventory.api import codes
from bemfarma.modules.inventory.api.schemas import (
    SkuAvailabilitySchema,
    StockAdjustmentSchema,
    StockBatchPageSchema,
    StockBatchSchema,
    StockMovementSchema,
    StockReceiptSchema,
)
from bemfarma.modules.inventory.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from bemfarma.modules.inventory.dependencies import get_inventory_staff_service
from bemfarma.modules.inventory.dtos import StockAdjustmentInput, StockReceiptInput
from bemfarma.modules.inventory.exceptions import (
    AdjustmentBelowReservedError,
    DuplicateStockMovementError,
    InvalidStockAdjustmentError,
    InvalidStockReceiptError,
    StockItemNotFoundError,
)
from bemfarma.modules.inventory.interfaces import InventoryStaffService
from bemfarma.platform.auth.dependencies import AccessClaims
from bemfarma.platform.http import codes as http_codes
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.responses import success_response

logger = logging.getLogger(__name__)


def inventory_service(session: Annotated[Session, Depends(get_session)]) -> InventoryStaffService:
    return get_inventory_staff_service(session)


Inventory = Annotated[InventoryStaffService, Depends(inventory_service)]


def current_staff_id(claims: AccessClaims, service: Inventory) -> uuid.UUID:
    """Subject of a valid access token that belongs to an active staff member, else 403."""
    if not service.is_active_staff(user_id=claims.subject):
        logger.info('inventory.staff_access_denied', extra={'user_id': str(claims.subject)})
        raise HttpError(status.HTTP_403_FORBIDDEN, http_codes.FORBIDDEN)
    return claims.subject


StaffId = Annotated[uuid.UUID, Depends(current_staff_id)]

router = APIRouter(prefix='/inventory', tags=['inventory'])


@router.post('/receipts/', name='inventory:stock-receipt')
def receive_stock(body: StockReceiptSchema, staff_id: StaffId, service: Inventory) -> JSONResponse:
    receipt = StockReceiptInput(
        sku_id=body.sku_id,
        batch_code=body.batch_code,
        expires_at=body.expires_at,
        quantity=body.quantity,
        actor_id=staff_id,
        idempotency_key=body.idempotency_key,
        note=body.note,
    )
    try:
        movement = service.receive_stock(receipt=receipt)
    except InvalidStockReceiptError as error:
        logger.warning('inventory.stock_receipt_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except DuplicateStockMovementError as error:
        logger.warning('inventory.stock_receipt_conflict', extra={'reason': error.code})
        raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
    logger.info('inventory.stock_received_via_api', extra={'movement_id': str(movement.id)})
    return success_response(
        codes.STOCK_RECEIVED,
        StockMovementSchema.model_validate(movement),
        http_status=status.HTTP_201_CREATED,
    )


@router.post('/batches/{stock_item_id:uuid}/adjustments/', name='inventory:stock-adjustment')
def adjust_stock(
    stock_item_id: uuid.UUID, body: StockAdjustmentSchema, staff_id: StaffId, service: Inventory
) -> JSONResponse:
    adjustment = StockAdjustmentInput(
        stock_item_id=stock_item_id,
        quantity_delta=body.quantity_delta,
        reason=body.reason.value,
        actor_id=staff_id,
        idempotency_key=body.idempotency_key,
        note=body.note,
    )
    try:
        movement = service.adjust_stock(adjustment=adjustment)
    except StockItemNotFoundError as error:
        logger.warning('inventory.stock_adjustment_not_found', extra={'stock_item_id': str(stock_item_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    except InvalidStockAdjustmentError as error:
        logger.warning('inventory.stock_adjustment_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except (AdjustmentBelowReservedError, DuplicateStockMovementError) as error:
        logger.warning('inventory.stock_adjustment_conflict', extra={'reason': error.code})
        raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
    logger.info('inventory.stock_adjusted_via_api', extra={'movement_id': str(movement.id)})
    return success_response(
        codes.STOCK_ADJUSTED,
        StockMovementSchema.model_validate(movement),
        http_status=status.HTTP_201_CREATED,
    )


@router.get('/batches/', name='inventory:batch-list')
def list_batches(
    staff_id: StaffId,
    service: Inventory,
    sku_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JSONResponse:
    page = service.list_batches(sku_id=sku_id, limit=limit, offset=offset)
    logger.info('inventory.batches_listed', extra={'count': len(page.items), 'staff_id': str(staff_id)})
    body = StockBatchPageSchema(
        count=page.total,
        limit=page.limit,
        offset=page.offset,
        results=[StockBatchSchema.model_validate(item) for item in page.items],
    )
    return success_response(codes.BATCHES_LISTED, body, http_status=status.HTTP_200_OK)


@router.get('/skus/{sku_id:uuid}/availability/', name='inventory:sku-availability')
def get_sku_availability(
    sku_id: uuid.UUID, delivery_date: date, staff_id: StaffId, service: Inventory
) -> JSONResponse:
    availability = service.get_sku_availability(sku_id=sku_id, delivery_date=delivery_date)
    logger.info('inventory.availability_retrieved', extra={'sku_id': str(sku_id), 'staff_id': str(staff_id)})
    return success_response(
        codes.AVAILABILITY_RETRIEVED,
        SkuAvailabilitySchema.model_validate(availability),
        http_status=status.HTTP_200_OK,
    )
