"""Settings validation at startup (ADR 0009, ADR 0015)."""

import pytest
from pydantic import ValidationError

from config.environment import Settings
from tests.architecture.constants import VALID_ENVIRONMENT


@pytest.fixture
def environment(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name, value in VALID_ENVIRONMENT.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def build_settings() -> Settings:
    return Settings()


def test_valid_environment_builds_settings(environment: pytest.MonkeyPatch) -> None:
    settings = build_settings()

    assert settings.database_url.drivername == 'postgresql+psycopg'
    assert settings.database_url.database == VALID_ENVIRONMENT['POSTGRES_DB']
    assert settings.jwt_access_token_ttl.total_seconds() == int(
        VALID_ENVIRONMENT['JWT_ACCESS_TOKEN_TTL_SECONDS']
    )


@pytest.mark.parametrize('name', ['POSTGRES_HOST', 'JWT_SIGNING_KEY', 'REDIS_URL', 'KAFKA_BOOTSTRAP_SERVERS'])
def test_missing_or_blank_required_variables_prevent_startup(
    environment: pytest.MonkeyPatch, name: str
) -> None:
    environment.setenv(name, '  ')
    with pytest.raises(ValidationError):
        build_settings()
    environment.delenv(name)
    with pytest.raises(ValidationError):
        build_settings()


@pytest.mark.parametrize(
    ('name', 'value'),
    [
        ('JWT_SIGNING_KEY', 'short'),
        ('JWT_ACCESS_TOKEN_TTL_SECONDS', '0'),
        ('LOG_LEVEL', 'VERBOSE'),
        ('TRANSITIONS_BACKEND', 'go'),
        ('APP_DEBUG', 'maybe'),
        ('DOCS_DIAGRAM_ACCESS', 'public'),
        ('PHARMACY_STATE', 'XX'),
        ('ACCOUNTS_AUTH_THROTTLE_RATE', '10/fortnight'),
    ],
)
def test_invalid_values_prevent_startup(environment: pytest.MonkeyPatch, name: str, value: str) -> None:
    environment.setenv(name, value)
    with pytest.raises(ValidationError):
        build_settings()
