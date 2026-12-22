import uuid
from collections.abc import Iterator
from datetime import timedelta
from http import HTTPStatus

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from bemfarma.platform.auth.constants import ACCESS_KIND
from bemfarma.platform.auth.dependencies import AuthenticatedSubject, StaffSubject
from bemfarma.platform.auth.tokens import TokenSettings, issue_token
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.handlers import register_exception_handlers

SIGNING_KEY = 'synthetic-signing-key-with-at-least-32-characters'
TOKEN_SETTINGS = TokenSettings(
    signing_key=SIGNING_KEY, access_ttl=timedelta(minutes=5), refresh_ttl=timedelta(days=1)
)
CUSTOMER_URL = '/customer'
STAFF_URL = '/staff'


class FakeSubjectDirectory:
    """In-memory accounts: active users, the staff among them, and nothing else."""

    def __init__(self, *, active: set[uuid.UUID], staff: set[uuid.UUID]) -> None:
        self.active = active
        self.staff = staff

    def is_active_user(self, session: Session, *, user_id: uuid.UUID) -> bool:
        return user_id in self.active

    def is_active_staff(self, session: Session, *, user_id: uuid.UUID) -> bool:
        return user_id in self.active and user_id in self.staff


def unbound_session() -> Iterator[Session]:
    with Session() as session:
        yield session


def build_client(directory: FakeSubjectDirectory) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.state.token_settings = TOKEN_SETTINGS
    app.state.subject_directory = directory
    app.dependency_overrides[get_session] = unbound_session

    @app.get(CUSTOMER_URL)
    def customer(subject: AuthenticatedSubject) -> JSONResponse:
        return JSONResponse({'subject': str(subject)})

    @app.get(STAFF_URL)
    def staff(subject: StaffSubject) -> JSONResponse:
        return JSONResponse({'subject': str(subject)})

    return TestClient(app)


def bearer(user_id: uuid.UUID) -> dict[str, str]:
    issued = issue_token(
        signing_key=SIGNING_KEY, subject=user_id, token_type=ACCESS_KIND, ttl=timedelta(minutes=5)
    )
    return {'Authorization': f'Bearer {issued.token}'}


@pytest.fixture
def accounts() -> dict[str, uuid.UUID]:
    return {'customer': uuid.uuid4(), 'staff': uuid.uuid4(), 'inactive': uuid.uuid4()}


@pytest.fixture
def client(accounts: dict[str, uuid.UUID]) -> TestClient:
    directory = FakeSubjectDirectory(
        active={accounts['customer'], accounts['staff']}, staff={accounts['staff'], accounts['inactive']}
    )
    return build_client(directory)


def test_active_users_are_authenticated(client: TestClient, accounts: dict[str, uuid.UUID]) -> None:
    response = client.get(CUSTOMER_URL, headers=bearer(accounts['customer']))

    assert (response.status_code, response.json()) == (HTTPStatus.OK, {'subject': str(accounts['customer'])})


def test_inactive_users_get_the_invalid_token_401(client: TestClient, accounts: dict[str, uuid.UUID]) -> None:
    response = client.get(CUSTOMER_URL, headers=bearer(accounts['inactive']))

    assert (response.status_code, response.json()['detail']) == (
        HTTPStatus.UNAUTHORIZED,
        'error.auth_token_invalid',
    )
    assert response.headers['WWW-Authenticate'] == 'Bearer'


def test_anonymous_requests_get_401_on_both_dependencies(client: TestClient) -> None:
    for url in (CUSTOMER_URL, STAFF_URL):
        response = client.get(url)

        assert (response.status_code, response.json()['detail']) == (
            HTTPStatus.UNAUTHORIZED,
            'error.not_authenticated',
        )


def test_only_active_staff_pass_the_staff_dependency(
    client: TestClient, accounts: dict[str, uuid.UUID]
) -> None:
    staff = client.get(STAFF_URL, headers=bearer(accounts['staff']))
    customer = client.get(STAFF_URL, headers=bearer(accounts['customer']))
    inactive_staff = client.get(STAFF_URL, headers=bearer(accounts['inactive']))

    assert (staff.status_code, staff.json()) == (HTTPStatus.OK, {'subject': str(accounts['staff'])})
    assert (customer.status_code, customer.json()['detail']) == (HTTPStatus.FORBIDDEN, 'error.forbidden')
    assert (inactive_staff.status_code, inactive_staff.json()['detail']) == (
        HTTPStatus.FORBIDDEN,
        'error.forbidden',
    )


def test_an_unwired_subject_directory_is_a_configuration_error() -> None:
    app = FastAPI()
    app.state.token_settings = TOKEN_SETTINGS
    app.state.subject_directory = None
    app.dependency_overrides[get_session] = unbound_session

    @app.get(CUSTOMER_URL)
    def customer(subject: AuthenticatedSubject) -> JSONResponse:
        return JSONResponse({'subject': str(subject)})

    with pytest.raises(RuntimeError, match='no subject directory'):
        TestClient(app).get(CUSTOMER_URL, headers=bearer(uuid.uuid4()))
