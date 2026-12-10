"""DRF views that translate HTTP into commands and queries."""

import uuid
from dataclasses import asdict

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from bemfarma.modules.catalog.api import codes
from bemfarma.modules.catalog.api.serializers import ProductListQuerySerializer, ProductSerializer
from bemfarma.modules.catalog.errors import ProductNotFoundError
from bemfarma.modules.catalog.queries import get_product, list_active_products
from bemfarma.platform.http.responses import error_response, success_response


class ProductListView(APIView):
    """Public, paginated listing of active products. Prices belong to the pricing context."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        query = ProductListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        page = list_active_products(
            limit=query.validated_data['limit'], offset=query.validated_data['offset']
        )
        return success_response(
            codes.PRODUCTS_LISTED,
            {
                'count': page.total,
                'limit': page.limit,
                'offset': page.offset,
                'results': [ProductSerializer(asdict(item)).data for item in page.items],
            },
        )


class ProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request, product_id: uuid.UUID) -> Response:
        try:
            product = get_product(product_id=product_id)
        except ProductNotFoundError as error:
            return error_response(error.code, status.HTTP_404_NOT_FOUND)
        return success_response(codes.PRODUCT_RETRIEVED, ProductSerializer(asdict(product)).data)
