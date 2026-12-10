"""DRF views: validate input, call the injected service, translate domain exceptions to HTTP."""

import logging
import uuid
from dataclasses import asdict

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from bemfarma.modules.catalog.api import codes
from bemfarma.modules.catalog.api.serializers import ProductListQuerySerializer, ProductSerializer
from bemfarma.modules.catalog.dependencies import get_catalog_query_service
from bemfarma.modules.catalog.exceptions import ProductNotFoundError
from bemfarma.platform.http.drf.responses import success_response
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)


class ProductListView(APIView):
    """Public, paginated listing of active products. Prices belong to the pricing context."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        query = ProductListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        service = get_catalog_query_service()
        page = service.list_active_products(
            limit=query.validated_data['limit'], offset=query.validated_data['offset']
        )
        logger.info(
            'catalog.products_listed',
            extra={'count': len(page.items), 'limit': page.limit, 'offset': page.offset},
        )
        return success_response(
            codes.PRODUCTS_LISTED,
            {
                'count': page.total,
                'limit': page.limit,
                'offset': page.offset,
                'results': [ProductSerializer(asdict(item)).data for item in page.items],
            },
            http_status=status.HTTP_200_OK,
        )


class ProductDetailView(APIView):
    """Public detail of one active product."""

    permission_classes = [AllowAny]

    def get(self, request: Request, product_id: uuid.UUID) -> Response:
        service = get_catalog_query_service()
        try:
            product = service.get_product(product_id=product_id)
        except ProductNotFoundError as error:
            logger.warning('catalog.product_retrieval_failed', extra={'product_id': str(product_id)})
            raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
        logger.info('catalog.product_retrieved', extra={'product_id': str(product_id)})
        return success_response(
            codes.PRODUCT_RETRIEVED, ProductSerializer(asdict(product)).data, http_status=status.HTTP_200_OK
        )
