"""SQLAlchemy engine, session factory, and unit of work (ADR 0015).

Processes build one engine at startup from `Settings.database_url` and hand out short-lived
sessions: one per HTTP request (`bemfarma.platform.http.dependencies.get_session`) and one per
task or consumed message (`with get_session_factory()() as session`).

Sessions never begin a transaction implicitly (`autobegin=False`): every read and write runs
inside `atomic(session)`, so "am I inside a transaction?" has a precise answer, which the outbox
relies on (ADR 0004).
"""

import logging
import secrets
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import psycopg
from sqlalchemy import URL, CursorResult, Engine, create_engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

SessionFactory = sessionmaker[Session]

_configured: dict[str, SessionFactory] = {}
_FACTORY_KEY = 'session_factory'

# PostgreSQL SQLSTATEs worth retrying in a fresh transaction: deadlock and serialization failure.
TRANSIENT_SQLSTATES = frozenset({'40P01', '40001'})
DEFAULT_TRANSIENT_RETRY_ATTEMPTS = 3
DEFAULT_TRANSIENT_RETRY_BASE_DELAY_SECONDS = 0.05

logger = logging.getLogger(__name__)
_jitter = secrets.SystemRandom()


def create_database_engine(url: URL) -> Engine:
    """`hide_parameters` keeps bound values (CPF, password hashes) out of error messages and logs."""
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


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


def transient_sqlstate(error: BaseException) -> str | None:
    """The SQLSTATE of a deadlock or serialization failure raised through SQLAlchemy, else None."""
    if isinstance(error, DBAPIError) and isinstance(error.orig, psycopg.Error):
        sqlstate = error.orig.sqlstate
        if sqlstate in TRANSIENT_SQLSTATES:
            return sqlstate
    return None


def run_with_transient_retry[T](
    operation: Callable[[], T],
    *,
    session: Session,
    attempts: int = DEFAULT_TRANSIENT_RETRY_ATTEMPTS,
    base_delay_seconds: float = DEFAULT_TRANSIENT_RETRY_BASE_DELAY_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Run `operation`, retrying deadlocks and serialization failures (handoff section 5).

    Only SQLSTATE 40P01 (deadlock) and 40001 (serialization failure) are retried, at most
    `attempts` runs in total, waiting a jittered exponential backoff from `base_delay_seconds`
    between them; any other error propagates immediately, and the last transient error propagates
    once the attempts are exhausted. `operation` must open its own top-level transactions on
    `session` (through `atomic`), so a retry re-runs whole transactions: calling this while
    `session` already has a transaction open is refused, because only the savepoint would retry.
    """
    if attempts < 1:
        raise ValueError(f'attempts must be at least 1, got {attempts}.')
    if session.in_transaction():
        raise RuntimeError(
            'run_with_transient_retry must wrap a whole transaction; call it before opening one.'
        )
    attempt = 1
    while True:
        try:
            return operation()
        except DBAPIError as error:
            sqlstate = transient_sqlstate(error)
            if sqlstate is None:
                raise
            if session.in_transaction():
                session.rollback()
            if attempt >= attempts:
                logger.error(
                    'database.transient_retry_exhausted',
                    extra={'sqlstate': sqlstate, 'attempts': attempts},
                )
                raise
            delay = _jitter.uniform(0, base_delay_seconds * 2 ** (attempt - 1))
            logger.warning(
                'database.transient_retry',
                extra={
                    'sqlstate': sqlstate,
                    'attempt': attempt,
                    'attempts': attempts,
                    'delay_seconds': round(delay, 4),
                },
            )
            sleep(delay)
            attempt += 1
