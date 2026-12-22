"""Application settings for the FastAPI stack (ADR 0015), read from the environment once at startup.

Every process (API, Celery worker and beat, Alembic, CLI commands) calls `get_settings()`. Missing
or invalid values fail at startup with the variable's name. Environment variable names match
`.env.example`.
"""

from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, PositiveInt, StringConstraints, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from bemfarma.architecture.access_modes import DocsDiagramAccess, parse_docs_diagram_access
from bemfarma.platform.auth.constants import MIN_SIGNING_KEY_LENGTH
from bemfarma.platform.auth.tokens import TokenSettings
from bemfarma.platform.http.rate_limit import Rate, parse_rate, parse_trusted_proxies
from bemfarma.shared.brazil import BrazilianState
from bemfarma.shared.feature_flags import TransitionsBackend, parse_transitions_backend
from config.constants import DOCS_DIAGRAM_DATA_FILE

LogLevel = Literal['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

DATABASE_DRIVER = 'postgresql+psycopg'
BACKEND_DIR = Path(__file__).resolve().parent.parent
# The local-study key shipped in `.env.example`; accepted only while APP_DEBUG=true.
PLACEHOLDER_JWT_SIGNING_KEY = 'change-me-local-development-only-jwt-signing-key'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False, env_ignore_empty=True, frozen=True)

    log_level: LogLevel = 'INFO'
    app_debug: bool = False
    transitions_backend: TransitionsBackend = TransitionsBackend.PYTHON

    jwt_signing_key: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=MIN_SIGNING_KEY_LENGTH)
    ]
    jwt_access_token_ttl_seconds: PositiveInt = 300
    jwt_refresh_token_ttl_seconds: PositiveInt = 7 * 24 * 3600
    accounts_auth_throttle_rate: RequiredText = '10/minute'
    # Proxies whose `X-Forwarded-For` names the client for rate limits; read by uvicorn itself, and
    # validated here so a typo fails at startup. Empty trusts none.
    forwarded_allow_ips: str = ''

    postgres_host: RequiredText
    postgres_port: PositiveInt = 5432
    postgres_db: RequiredText
    postgres_user: RequiredText
    postgres_password: RequiredText

    redis_url: RequiredText
    redis_cache_url: RequiredText
    kafka_bootstrap_servers: RequiredText

    # The pharmacy's registered state (UF); delivery and pricing accept only this state (ADR 0008).
    pharmacy_state: BrazilianState = BrazilianState.SP
    inventory_reservation_ttl_seconds: PositiveInt = 900
    inventory_expiration_interval_seconds: PositiveInt = 60
    messaging_relay_interval_seconds: PositiveInt = 5
    messaging_max_publish_attempts: PositiveInt = 10
    kafka_topic_partitions: PositiveInt = 3
    kafka_replication_factor: PositiveInt = 1

    # Architecture explorer (/docs-diagram, ADR 0014): staff-only in debug, disabled otherwise.
    docs_diagram_access_mode: str | None = Field(default=None, validation_alias='DOCS_DIAGRAM_ACCESS')
    docs_diagram_data_path: Path = BACKEND_DIR / DOCS_DIAGRAM_DATA_FILE

    @field_validator('log_level', mode='before')
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator('transitions_backend', mode='before')
    @classmethod
    def require_implemented_backend(cls, value: object) -> object:
        """ADR 0009: an unimplemented backend prevents startup."""
        return parse_transitions_backend(value) if isinstance(value, str) else value

    @field_validator('accounts_auth_throttle_rate')
    @classmethod
    def require_valid_rate(cls, value: str) -> str:
        parse_rate(value)
        return value

    @field_validator('forwarded_allow_ips')
    @classmethod
    def require_valid_trusted_proxies(cls, value: str) -> str:
        parse_trusted_proxies(value)
        return value

    @model_validator(mode='after')
    def reject_placeholder_signing_key_outside_debug(self) -> 'Settings':
        if not self.app_debug and self.jwt_signing_key == PLACEHOLDER_JWT_SIGNING_KEY:
            raise ValueError(
                'JWT_SIGNING_KEY still holds the .env.example placeholder while APP_DEBUG=false; '
                'set a unique random secret of at least 32 characters, or APP_DEBUG=true for '
                'local study.'
            )
        return self

    @model_validator(mode='after')
    def require_known_docs_diagram_access(self) -> 'Settings':
        parse_docs_diagram_access(self.docs_diagram_access_mode, debug=self.app_debug)
        return self

    @property
    def debug(self) -> bool:
        return self.app_debug

    @property
    def docs_diagram_access(self) -> DocsDiagramAccess:
        return parse_docs_diagram_access(self.docs_diagram_access_mode, debug=self.app_debug)

    @property
    def accounts_auth_rate(self) -> Rate:
        return parse_rate(self.accounts_auth_throttle_rate)

    @property
    def token_settings(self) -> TokenSettings:
        return TokenSettings(
            signing_key=self.jwt_signing_key,
            access_ttl=self.jwt_access_token_ttl,
            refresh_ttl=self.jwt_refresh_token_ttl,
        )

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
