from fastapi import status
from fastapi.testclient import TestClient

from bemfarma.platform.http import codes
from bemfarma.platform.http.constants import REQUEST_ID_HEADER
from config.constants import API_PREFIX


def test_health_reports_a_reachable_database(api_client: TestClient) -> None:
    response = api_client.get(f'{API_PREFIX}/health/')

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {'detail': codes.PLATFORM_HEALTHY, 'data': {}}


def test_every_response_carries_a_request_id(api_client: TestClient) -> None:
    generated = api_client.get(f'{API_PREFIX}/health/')
    forwarded = api_client.get(f'{API_PREFIX}/health/', headers={REQUEST_ID_HEADER: 'req-123'})

    assert generated.headers[REQUEST_ID_HEADER]
    assert forwarded.headers[REQUEST_ID_HEADER] == 'req-123'
