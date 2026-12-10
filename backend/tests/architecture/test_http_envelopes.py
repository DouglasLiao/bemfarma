import pytest

from bemfarma.platform.http.exception_handler import field_codes
from bemfarma.platform.http.responses import error_response, success_response


def test_field_codes_flatten_nested_validation_codes() -> None:
    raw = {'limit': ['max_value'], 'address': {'state': ['invalid_choice']}, 'non_field_errors': ['invalid']}

    assert field_codes(raw) == {
        'limit': ['error.validation_max_value'],
        'address.state': ['error.validation_invalid_choice'],
        'non_field_errors': ['error.validation_invalid'],
    }


def test_envelopes_reject_codes_with_the_wrong_prefix() -> None:
    with pytest.raises(ValueError):
        success_response('error.catalog_product_not_found', {})
    with pytest.raises(ValueError):
        error_response('success.catalog_products_listed', 400)
