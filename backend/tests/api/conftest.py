"""Fixtures for tests that drive the FastAPI application."""

from collections.abc import Iterator

import pytest
from django.db import connection as django_connection
from fastapi.testclient import TestClient

from config.app import create_app
from config.environment import Settings, get_settings


@pytest.fixture
def api_settings(db: None) -> Settings:
    """Settings pointing at the test database that pytest-django created."""
    return get_settings().model_copy(update={'postgres_db': str(django_connection.settings_dict['NAME'])})


@pytest.fixture
def api_client(api_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(api_settings)) as client:
        yield client
