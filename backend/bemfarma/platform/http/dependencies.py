"""FastAPI dependencies shared by every context's routes."""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy.orm import Session, sessionmaker


def get_session(request: Request) -> Iterator[Session]:
    """One session per request, closed afterwards. Commands open their own transaction on it."""
    session_factory = request.app.state.session_factory
    if not isinstance(session_factory, sessionmaker):
        raise RuntimeError('The application has no session factory; build it with config.app.create_app().')
    with session_factory() as session:
        yield session
