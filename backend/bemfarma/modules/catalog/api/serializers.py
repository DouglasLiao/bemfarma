"""Request validation and response serialization."""

from rest_framework import serializers

from bemfarma.modules.catalog.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE


class ProductListQuerySerializer(serializers.Serializer[dict[str, int]]):
    limit = serializers.IntegerField(min_value=1, max_value=MAX_PAGE_SIZE, default=DEFAULT_PAGE_SIZE)
    offset = serializers.IntegerField(min_value=0, default=0)


class ProductSerializer(serializers.Serializer[dict[str, object]]):
    id = serializers.UUIDField()
    sku_code = serializers.CharField()
    name = serializers.CharField()
    active_ingredient = serializers.CharField()
    concentration = serializers.CharField()
    presentation = serializers.CharField()
    manufacturer = serializers.CharField()
    anvisa_registration = serializers.CharField()
    ean = serializers.CharField()
    label_classification = serializers.CharField()
    product_type = serializers.CharField()
    continuous_use = serializers.BooleanField()
