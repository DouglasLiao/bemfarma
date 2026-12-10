import json
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from pytest_django.fixtures import Settings
from rest_framework import status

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
    TEST_PASSWORD,
)

GRAPH = {'schemaVersion': '1.0', 'project': {'name': 'BemFarma'}, 'nodes': [{'id': 'a'}], 'edges': []}


@pytest.fixture
def graph_file(tmp_path: Path, settings: Settings) -> Path:
    path = tmp_path / 'architecture.json'
    path.write_text(json.dumps(GRAPH), encoding='utf-8')
    settings.DOCS_DIAGRAM_DATA_PATH = path
    settings.DOCS_DIAGRAM_ACCESS = DocsDiagramAccess.STAFF
    return path


def _login(client: Client, *, staff: bool) -> None:
    user_model = get_user_model()
    email = STAFF_EMAIL if staff else CUSTOMER_EMAIL
    if staff:
        user_model.objects.create_superuser(email, TEST_PASSWORD)
    else:
        user_model.objects.create_user(email, TEST_PASSWORD)
    assert client.login(email=email, password=TEST_PASSWORD)


@pytest.mark.django_db
def test_staff_receives_the_graph_in_a_coded_envelope(client: Client, graph_file: Path) -> None:
    _login(client, staff=True)

    response = client.get(DATA_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {'detail': 'success.docs_diagram_retrieved', 'data': GRAPH}


@pytest.mark.django_db
def test_metadata_omits_nodes_and_edges(client: Client, graph_file: Path) -> None:
    _login(client, staff=True)

    body = client.get(METADATA_URL).json()

    assert body['detail'] == 'success.docs_diagram_metadata_retrieved'
    assert body['data'] == {'schemaVersion': '1.0', 'project': {'name': 'BemFarma'}}


@pytest.mark.django_db
def test_anonymous_and_non_staff_users_are_refused(client: Client, graph_file: Path) -> None:
    anonymous = client.get(DATA_URL)
    _login(client, staff=False)
    customer = client.get(DATA_URL)

    assert anonymous.status_code == status.HTTP_403_FORBIDDEN
    assert anonymous.json() == {'detail': 'error.not_authenticated'}
    assert customer.status_code == status.HTTP_403_FORBIDDEN
    assert customer.json() == {'detail': 'error.forbidden'}


@pytest.mark.django_db
def test_disabled_explorer_answers_not_found_even_for_staff(
    client: Client, graph_file: Path, settings: Settings
) -> None:
    settings.DOCS_DIAGRAM_ACCESS = DocsDiagramAccess.DISABLED
    _login(client, staff=True)

    response = client.get(DATA_URL)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {'detail': 'error.not_found'}


@pytest.mark.django_db
@pytest.mark.parametrize('content', [None, 'not json', '[]'])
def test_missing_or_unreadable_graph_is_unavailable(
    client: Client, graph_file: Path, content: str | None
) -> None:
    if content is None:
        graph_file.unlink()
    else:
        graph_file.write_text(content, encoding='utf-8')
    _login(client, staff=True)

    response = client.get(DATA_URL)

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json() == {'detail': 'error.docs_diagram_unavailable'}


def test_access_mode_defaults_depend_on_debug() -> None:
    assert parse_docs_diagram_access(None, debug=True) == DocsDiagramAccess.STAFF
    assert parse_docs_diagram_access('', debug=False) == DocsDiagramAccess.DISABLED
    assert parse_docs_diagram_access(' Staff ', debug=False) == DocsDiagramAccess.STAFF
    with pytest.raises(UnsupportedDocsDiagramAccessError):
        parse_docs_diagram_access('public', debug=True)
