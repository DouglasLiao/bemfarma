"""SQLAlchemy engine and session factory (ADR 0015).

Processes build one engine at startup from `Settings.database_url` and hand out short-lived
sessions: one per HTTP request (`bemfarma.platform.http.dependencies.get_session`) and one per
task or consumed message (`with session_factory() as session`).
"""

from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

SessionFactory = sessionmaker[Session]


def create_database_engine(url: URL) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> SessionFactory:
    """Sessions do not expire loaded objects on commit, so DTOs can be built after the commit."""
    return sessionmaker(bind=engine, expire_on_commit=False)
