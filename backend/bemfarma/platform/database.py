"""SQLAlchemy engine, session factory, and unit of work (ADR 0015).

Processes build one engine at startup from `Settings.database_url` and hand out short-lived
sessions: one per HTTP request (`bemfarma.platform.http.dependencies.get_session`) and one per
task or consumed message (`with get_session_factory()() as session`).

Sessions never begin a transaction implicitly (`autobegin=False`): every read and write runs
inside `atomic(session)`, so "am I inside a transaction?" has a precise answer, which the outbox
relies on (ADR 0004).
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy import URL, CursorResult, Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

SessionFactory = sessionmaker[Session]

_configured: dict[str, SessionFactory] = {}
_FACTORY_KEY = 'session_factory'


def create_database_engine(url: URL) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> SessionFactory:
    """Sessions keep loaded objects after commit, so DTOs can be built once the transaction ends."""
    return sessionmaker(bind=engine, expire_on_commit=False, autobegin=False)


def configure_session_factory(factory: SessionFactory) -> None:
    """Called once by each composition root (API lifespan, Celery app, tests)."""
    _configured[_FACTORY_KEY] = factory


def get_session_factory() -> SessionFactory:
    """The process-wide factory, for entry points that are not HTTP requests (tasks, consumers)."""
    factory = _configured.get(_FACTORY_KEY)
    if factory is None:
        raise RuntimeError(
            'No session factory configured; the process entry point must call configure_session_factory().'
        )
    return factory


@contextmanager
def atomic(session: Session) -> Iterator[None]:
    """`transaction.atomic()` for SQLAlchemy: a transaction, or a savepoint when one is open.

    Commits (or releases the savepoint) on success and rolls back on any exception, so callers
    can compose commands inside their own transaction (for example, checkout calling `reserve`).
    """
    if session.in_transaction():
        with session.begin_nested():
            yield
    else:
        with session.begin():
            yield


def affected_rows(result: object) -> int:
    """Rows changed by an `UPDATE`/`DELETE`; guarded updates compare it with the expected count."""
    if not isinstance(result, CursorResult):
        raise TypeError(f'Expected the result of an UPDATE or DELETE, got {type(result).__name__}.')
    return result.rowcount


def run_with_transient_retry[T](operation: Callable[[], T], *, attempts: int, base_delay_seconds: float) -> T:
    """Run `operation` in a fresh transaction, retrying deadlocks and serialization failures.

    Phase 1 skeleton (handoff section 5). Planned behavior: retry only SQLSTATE 40P01 (deadlock)
    and 40001 (serialization failure), at most `attempts` times with jittered exponential backoff
    from `base_delay_seconds`, logging each retry; any other error propagates immediately. Must
    wrap a whole top-level transaction, never a savepoint inside the caller's.
    """
    raise NotImplementedError('run_with_transient_retry is part of the Phase 1 skeleton.')
