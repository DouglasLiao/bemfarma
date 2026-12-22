"""The `.env.example` JWT signing key is refused outside debug (ADR 0011, ADR 0015)."""

import pytest
from pydantic import ValidationError

from config.environment import PLACEHOLDER_JWT_SIGNING_KEY, Settings
from tests.architecture.constants import VALID_ENVIRONMENT


@pytest.fixture
def environment(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name, value in VALID_ENVIRONMENT.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_placeholder_key_prevents_startup_without_debug(environment: pytest.MonkeyPatch) -> None:
    environment.setenv('APP_DEBUG', 'false')
    environment.setenv('JWT_SIGNING_KEY', PLACEHOLDER_JWT_SIGNING_KEY)

    with pytest.raises(ValidationError, match='JWT_SIGNING_KEY'):
        Settings()


def test_placeholder_key_with_surrounding_whitespace_is_still_refused(
    environment: pytest.MonkeyPatch,
) -> None:
    environment.setenv('APP_DEBUG', 'false')
    environment.setenv('JWT_SIGNING_KEY', f'  {PLACEHOLDER_JWT_SIGNING_KEY}  ')

    with pytest.raises(ValidationError, match='JWT_SIGNING_KEY'):
        Settings()


def test_placeholder_key_is_accepted_in_debug(environment: pytest.MonkeyPatch) -> None:
    environment.setenv('APP_DEBUG', 'true')
    environment.setenv('JWT_SIGNING_KEY', PLACEHOLDER_JWT_SIGNING_KEY)

    assert Settings().jwt_signing_key == PLACEHOLDER_JWT_SIGNING_KEY


def test_unique_key_is_accepted_without_debug(environment: pytest.MonkeyPatch) -> None:
    environment.setenv('APP_DEBUG', 'false')

    assert Settings().jwt_signing_key == VALID_ENVIRONMENT['JWT_SIGNING_KEY']
