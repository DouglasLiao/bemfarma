"""Every FastAPI error leaves as a coded envelope (ADR 0015)."""

import uuid
from typing import Annotated, Literal

import pytest
from fastapi import APIRouter, FastAPI, Query, status
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from bemfarma.platform.http import codes
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.handlers import field_name, register_exception_handlers, validation_field_codes
from bemfarma.platform.http.responses import error_response, success_response
from tests.api.constants import CONFLICT_CODE, CREATED_CODE, MAX_QUANTITY, PROBE_PREFIX


class AddressBody(BaseModel):
    state: Literal['SP', 'RJ']


class ProbeBody(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=5)]
    address: AddressBody


class ProbeOutput(BaseModel):
    id: uuid.UUID
    name: str


def probe_app() -> FastAPI:
    router = APIRouter()

    @router.post('/items/')
    def create_item(body: ProbeBody) -> JSONResponse:
        return success_response(
            CREATED_CODE, ProbeOutput(id=uuid.uuid4(), name=body.name), http_status=status.HTTP_201_CREATED
        )

    @router.get('/items/')
    def list_items(limit: Annotated[int, Query(ge=1, le=MAX_QUANTITY)] = 1) -> JSONResponse:
        return success_response(CREATED_CODE, {'results': [], 'limit': limit})

    @router.get('/conflict/')
    def conflict() -> JSONResponse:
        raise HttpError(status.HTTP_409_CONFLICT, CONFLICT_CODE)

    @router.get('/pending/')
    def pending() -> JSONResponse:
        raise NotImplementedError('Skeleton endpoint.')

    @router.get('/crash/')
    def crash() -> JSONResponse:
        raise RuntimeError('boom')

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix=PROBE_PREFIX)
    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(probe_app(), raise_server_exceptions=False)


def test_envelopes_reject_codes_with_the_wrong_prefix() -> None:
    with pytest.raises(ValueError):
        success_response('error.catalog_product_not_found', {})
    with pytest.raises(ValueError):
        error_response('success.catalog_products_listed', status.HTTP_400_BAD_REQUEST)


def test_http_error_requires_an_error_code() -> None:
    with pytest.raises(ValueError):
        HttpError(status.HTTP_409_CONFLICT, 'success.catalog_products_listed')


def test_success_envelope_serializes_models(client: TestClient) -> None:
    response = client.post(f'{PROBE_PREFIX}/items/', json={'name': 'Ana', 'address': {'state': 'SP'}})

    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body['detail'] == CREATED_CODE
    assert body['data']['name'] == 'Ana'
    assert uuid.UUID(body['data']['id'])


def test_http_error_is_rendered_as_a_coded_envelope(client: TestClient) -> None:
    response = client.get(f'{PROBE_PREFIX}/conflict/')

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {'detail': CONFLICT_CODE}


def test_validation_errors_list_coded_fields(client: TestClient) -> None:
    response = client.post(f'{PROBE_PREFIX}/items/', json={'name': 'Too long', 'address': {'state': 'XX'}})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json() == {
        'detail': codes.VALIDATION_FAILED,
        'fields': {
            'name': ['error.validation_max_length'],
            'address.state': ['error.validation_invalid_choice'],
        },
    }


def test_missing_and_out_of_range_values_use_the_known_codes(client: TestClient) -> None:
    missing = client.post(f'{PROBE_PREFIX}/items/', json={'address': {'state': 'SP'}})
    too_large = client.get(f'{PROBE_PREFIX}/items/', params={'limit': MAX_QUANTITY + 1})
    malformed = client.post(
        f'{PROBE_PREFIX}/items/', content=b'{', headers={'content-type': 'application/json'}
    )

    assert missing.json()['fields'] == {'name': ['error.validation_required']}
    assert too_large.json()['fields'] == {'limit': ['error.validation_max_value']}
    assert malformed.status_code == status.HTTP_400_BAD_REQUEST
    assert malformed.json()['detail'] == codes.VALIDATION_FAILED


def test_unknown_routes_and_methods_are_coded(client: TestClient) -> None:
    not_found = client.get(f'{PROBE_PREFIX}/missing/')
    wrong_method = client.delete(f'{PROBE_PREFIX}/items/')

    assert not_found.status_code == status.HTTP_404_NOT_FOUND
    assert not_found.json() == {'detail': codes.NOT_FOUND}
    assert wrong_method.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    assert wrong_method.json() == {'detail': codes.METHOD_NOT_ALLOWED}
    assert wrong_method.headers['allow']


def test_unhandled_exceptions_hide_details(client: TestClient) -> None:
    response = client.get(f'{PROBE_PREFIX}/crash/')

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.json() == {'detail': codes.INTERNAL}


def test_skeleton_endpoints_answer_not_implemented(client: TestClient) -> None:
    response = client.get(f'{PROBE_PREFIX}/pending/')

    assert response.status_code == status.HTTP_501_NOT_IMPLEMENTED
    assert response.json() == {'detail': codes.NOT_IMPLEMENTED}


def test_field_names_drop_the_request_part() -> None:
    assert field_name(('body', 'address', 'state')) == 'address.state'
    assert field_name(('query', 'limit')) == 'limit'
    assert field_name(('body',)) == 'non_field_errors'
    assert validation_field_codes([{'loc': ('body', 'lines', 0, 'quantity'), 'type': 'greater_than'}]) == {
        'lines.0.quantity': ['error.validation_min_value']
    }
