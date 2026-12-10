"""Application settings for the FastAPI stack (ADR 0015), read from the environment once at startup.

Every process (API, Celery worker and beat, Alembic, CLI commands) calls `get_settings()`. Missing
or invalid values fail at startup with the variable's name. Environment variable names match
`.env.example`; the Django settings module reads the same variables until the cleanup step.
"""

from datetime import timedelta
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, PositiveInt, StringConstraints, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from bemfarma.platform.auth.constants import MIN_SIGNING_KEY_LENGTH
from bemfarma.shared.feature_flags import TransitionsBackend, parse_transitions_backend

LogLevel = Literal['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

DATABASE_DRIVER = 'postgresql+psycopg'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False, env_ignore_empty=True, frozen=True)

    log_level: LogLevel = 'INFO'
    debug: bool = Field(default=False, validation_alias=AliasChoices('APP_DEBUG', 'DJANGO_DEBUG'))
    transitions_backend: TransitionsBackend = TransitionsBackend.PYTHON

    jwt_signing_key: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=MIN_SIGNING_KEY_LENGTH)
    ]
    jwt_access_token_ttl_seconds: PositiveInt = 300
    jwt_refresh_token_ttl_seconds: PositiveInt = 7 * 24 * 3600
    accounts_auth_throttle_rate: RequiredText = '10/minute'

    postgres_host: RequiredText
    postgres_port: PositiveInt = 5432
    postgres_db: RequiredText
    postgres_user: RequiredText
    postgres_password: RequiredText

    redis_url: RequiredText
    redis_cache_url: RequiredText
    kafka_bootstrap_servers: RequiredText

    inventory_reservation_ttl_seconds: PositiveInt = 900
    inventory_expiration_interval_seconds: PositiveInt = 60
    messaging_relay_interval_seconds: PositiveInt = 5
    messaging_max_publish_attempts: PositiveInt = 10
    kafka_topic_partitions: PositiveInt = 3
    kafka_replication_factor: PositiveInt = 1

    @field_validator('log_level', mode='before')
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator('transitions_backend', mode='before')
    @classmethod
    def require_implemented_backend(cls, value: object) -> object:
        """ADR 0009: an unimplemented backend prevents startup."""
        return parse_transitions_backend(value) if isinstance(value, str) else value

    @property
    def database_url(self) -> URL:
        return self.database_url_for(self.postgres_db)

    def database_url_for(self, database: str) -> URL:
        """URL of another database on the same server (for example, a test database)."""
        return URL.create(
            DATABASE_DRIVER,
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=database,
        )

    @property
    def jwt_access_token_ttl(self) -> timedelta:
        return timedelta(seconds=self.jwt_access_token_ttl_seconds)

    @property
    def jwt_refresh_token_ttl(self) -> timedelta:
        return timedelta(seconds=self.jwt_refresh_token_ttl_seconds)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
