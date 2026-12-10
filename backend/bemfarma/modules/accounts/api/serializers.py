"""Request validation and response serialization."""

from rest_framework import serializers

from bemfarma.shared.brazil import BrazilianState


class RegisterSerializer(serializers.Serializer[dict[str, str]]):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    full_name = serializers.CharField(max_length=150)
    cpf = serializers.CharField(max_length=14)


class LoginSerializer(serializers.Serializer[dict[str, str]]):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class RefreshTokenSerializer(serializers.Serializer[dict[str, str]]):
    refresh_token = serializers.CharField(max_length=2048)


class AddressInputSerializer(serializers.Serializer[dict[str, str | bool]]):
    recipient_name = serializers.CharField(max_length=150)
    postal_code = serializers.CharField(max_length=9)
    street = serializers.CharField(max_length=200)
    number = serializers.CharField(max_length=20)
    complement = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    district = serializers.CharField(max_length=100)
    city = serializers.CharField(max_length=100)
    state = serializers.ChoiceField(choices=BrazilianState.choices)
    make_default = serializers.BooleanField(required=False, default=False)


class CustomerSerializer(serializers.Serializer[dict[str, object]]):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    full_name = serializers.CharField()
    masked_cpf = serializers.CharField(allow_null=True)


class TokenPairSerializer(serializers.Serializer[dict[str, object]]):
    access_token = serializers.CharField()
    refresh_token = serializers.CharField()
    access_expires_at = serializers.DateTimeField()
    refresh_expires_at = serializers.DateTimeField()


class AddressSerializer(serializers.Serializer[dict[str, object]]):
    id = serializers.UUIDField()
    recipient_name = serializers.CharField()
    postal_code = serializers.CharField()
    street = serializers.CharField()
    number = serializers.CharField()
    complement = serializers.CharField()
    district = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    is_default = serializers.BooleanField()
