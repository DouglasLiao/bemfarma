"""Catalog routes: validate input, call the injected service, translate domain exceptions to HTTP."""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from bemfarma.modules.catalog.api import codes
from bemfarma.modules.catalog.api.schemas import ProductPageSchema, ProductSchema
from bemfarma.modules.catalog.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from bemfarma.modules.catalog.dependencies import get_catalog_query_service
from bemfarma.modules.catalog.exceptions import ProductNotFoundError
from bemfarma.modules.catalog.interfaces import CatalogQueryService
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.responses import success_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix='/catalog', tags=['catalog'])


def catalog_service(session: Annotated[Session, Depends(get_session)]) -> CatalogQueryService:
    return get_catalog_query_service(session)


CatalogService = Annotated[CatalogQueryService, Depends(catalog_service)]


@router.get('/products/', name='catalog:product-list')
def list_products(
    service: CatalogService,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JSONResponse:
    """Public, paginated listing of active products. Prices belong to the pricing context."""
    page = service.list_active_products(limit=limit, offset=offset)
    logger.info(
        'catalog.products_listed',
        extra={'count': len(page.items), 'limit': page.limit, 'offset': page.offset},
    )
    body = ProductPageSchema(
        count=page.total,
        limit=page.limit,
        offset=page.offset,
        results=[ProductSchema.model_validate(item) for item in page.items],
    )
    return success_response(codes.PRODUCTS_LISTED, body, http_status=status.HTTP_200_OK)


@router.get('/products/{product_id:uuid}/', name='catalog:product-detail')
def retrieve_product(product_id: uuid.UUID, service: CatalogService) -> JSONResponse:
    """Public detail of one active product."""
    try:
        product = service.get_product(product_id=product_id)
    except ProductNotFoundError as error:
        logger.warning('catalog.product_retrieval_failed', extra={'product_id': str(product_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    logger.info('catalog.product_retrieved', extra={'product_id': str(product_id)})
    return success_response(
        codes.PRODUCT_RETRIEVED, ProductSchema.model_validate(product), http_status=status.HTTP_200_OK
    )
