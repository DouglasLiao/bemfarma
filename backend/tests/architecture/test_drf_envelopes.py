import pytest
from rest_framework import status

from bemfarma.platform.http.drf.exception_handler import coded_exception_handler, field_codes
from bemfarma.platform.http.drf.exceptions import CodedAuthenticationFailed
from bemfarma.platform.http.drf.responses import error_response, success_response
from bemfarma.platform.http.exceptions import HttpError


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


def test_http_error_requires_an_error_code() -> None:
    with pytest.raises(ValueError):
        HttpError(status.HTTP_409_CONFLICT, 'success.catalog_products_listed')


def test_http_error_is_rendered_as_a_coded_envelope() -> None:
    response = coded_exception_handler(HttpError(status.HTTP_409_CONFLICT, 'error.catalog_sku_taken'), {})

    assert response is not None
    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data == {'detail': 'error.catalog_sku_taken'}


def test_coded_authentication_failures_keep_their_code_and_challenge() -> None:
    response = coded_exception_handler(CodedAuthenticationFailed('error.auth_token_expired'), {})

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data == {'detail': 'error.auth_token_expired'}
