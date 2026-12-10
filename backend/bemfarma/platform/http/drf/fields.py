"""Serializer fields shared by the HTTP adapters."""

from rest_framework import serializers

from bemfarma.shared.money import Money


class MoneyField(serializers.Field[Money, dict[str, object], dict[str, object], Money]):
    """Money on the wire: `{"cents": 1290, "currency": "BRL"}`. Integer cents only, never floats."""

    default_error_messages = {'invalid': 'Expected an object with integer "cents" and a "currency" code.'}

    def to_representation(self, value: Money) -> dict[str, object]:
        return {'cents': value.cents, 'currency': value.currency}

    def to_internal_value(self, data: object) -> Money:
        if not isinstance(data, dict):
            self.fail('invalid')
        cents = data.get('cents')
        currency = data.get('currency')
        if isinstance(cents, bool) or not isinstance(cents, int) or not isinstance(currency, str):
            self.fail('invalid')
        try:
            return Money(cents, currency)
        except ValueError:
            self.fail('invalid')
