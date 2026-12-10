import json
from pathlib import Path

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from bemfarma.architecture.access_modes import (
    DocsDiagramAccess,
    UnsupportedDocsDiagramAccessError,
    parse_docs_diagram_access,
)
from bemfarma.architecture.tests.constants import (
    CUSTOMER_EMAIL,
    DATA_URL,
    METADATA_URL,
    STAFF_EMAIL,
    STAFF_NAME,
    TEST_PASSWORD,
)
from bemfarma.modules.accounts.services import create_staff_user, register_customer
from config.constants import API_PREFIX
from tests.sqlalchemy_fixtures import ClientFactory

GRAPH = {'schemaVersion': '1.0', 'project': {'name': 'BemFarma'}, 'nodes': [{'id': 'a'}], 'edges': []}
LOGIN_URL = f'{API_PREFIX}/accounts/auth/login/'
CUSTOMER_CPF = '529.982.247-25'


@pytest.fixture
def graph_file(tmp_path: Path) -> Path:
    path = tmp_path / 'architecture.json'
    path.write_text(json.dumps(GRAPH), encoding='utf-8')
    return path


@pytest.fixture
def client(api_client_factory: ClientFactory, graph_file: Path) -> TestClient:
    return api_client_factory(
        docs_diagram_access_mode=DocsDiagramAccess.STAFF.value, docs_diagram_data_path=graph_file
    )


def bearer_for(client: TestClient, session: Session, *, staff: bool) -> dict[str, str]:
    email = STAFF_EMAIL if staff else CUSTOMER_EMAIL
    if staff:
        create_staff_user(session, email=email, password=TEST_PASSWORD, full_name=STAFF_NAME)
    else:
        register_customer(
            session, email=email, password=TEST_PASSWORD, full_name=STAFF_NAME, cpf=CUSTOMER_CPF
        )
    response = client.post(LOGIN_URL, json={'email': email, 'password': TEST_PASSWORD})
    assert response.status_code == status.HTTP_200_OK, response.json()
    return {'Authorization': f'Bearer {response.json()["data"]["access_token"]}'}


def test_staff_receives_the_graph_in_a_coded_envelope(client: TestClient, session: Session) -> None:
    response = client.get(DATA_URL, headers=bearer_for(client, session, staff=True))

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {'detail': 'success.docs_diagram_retrieved', 'data': GRAPH}


def test_metadata_omits_nodes_and_edges(client: TestClient, session: Session) -> None:
    body = client.get(METADATA_URL, headers=bearer_for(client, session, staff=True)).json()

    assert body['detail'] == 'success.docs_diagram_metadata_retrieved'
    assert body['data'] == {'schemaVersion': '1.0', 'project': {'name': 'BemFarma'}}


def test_anonymous_and_non_staff_users_are_refused(client: TestClient, session: Session) -> None:
    anonymous = client.get(DATA_URL)
    customer = client.get(DATA_URL, headers=bearer_for(client, session, staff=False))

    assert anonymous.status_code == status.HTTP_401_UNAUTHORIZED
    assert anonymous.json() == {'detail': 'error.not_authenticated'}
    assert customer.status_code == status.HTTP_403_FORBIDDEN
    assert customer.json() == {'detail': 'error.forbidden'}


def test_disabled_explorer_answers_not_found_even_for_staff(
    api_client_factory: ClientFactory, graph_file: Path, session: Session
) -> None:
    client = api_client_factory(
        docs_diagram_access_mode=DocsDiagramAccess.DISABLED.value, docs_diagram_data_path=graph_file
    )

    response = client.get(DATA_URL, headers=bearer_for(client, session, staff=True))

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {'detail': 'error.not_found'}


@pytest.mark.parametrize('content', [None, 'not json', '[]'])
def test_missing_or_unreadable_graph_is_unavailable(
    client: TestClient, session: Session, graph_file: Path, content: str | None
) -> None:
    if content is None:
        graph_file.unlink()
    else:
        graph_file.write_text(content, encoding='utf-8')

    response = client.get(DATA_URL, headers=bearer_for(client, session, staff=True))

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json() == {'detail': 'error.docs_diagram_unavailable'}


def test_access_mode_defaults_depend_on_debug() -> None:
    assert parse_docs_diagram_access(None, debug=True) == DocsDiagramAccess.STAFF
    assert parse_docs_diagram_access('', debug=False) == DocsDiagramAccess.DISABLED
    assert parse_docs_diagram_access(' Staff ', debug=False) == DocsDiagramAccess.STAFF
    with pytest.raises(UnsupportedDocsDiagramAccessError):
        parse_docs_diagram_access('public', debug=True)
