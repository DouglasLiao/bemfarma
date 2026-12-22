"""The expiration task retries transient database errors through the platform retry."""

import pytest
from psycopg import errors as pg_errors
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from bemfarma.modules.inventory import tasks
from bemfarma.modules.inventory.constants import TRANSIENT_RETRY_ATTEMPTS


def unbound_factory() -> sessionmaker[Session]:
    return sessionmaker(autobegin=False)


def test_expiration_task_retries_a_deadlock(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Session] = []

    def flaky_expire(session: Session) -> int:
        calls.append(session)
        if len(calls) == 1:
            raise OperationalError('SELECT 1', {}, pg_errors.DeadlockDetected())
        return 4

    monkeypatch.setattr(tasks, 'get_session_factory', unbound_factory)
    monkeypatch.setattr(tasks, 'expire_reservations', flaky_expire)

    assert tasks.expire_reservations_task() == 4
    assert len(calls) == 2


def test_expiration_task_gives_up_after_the_configured_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Session] = []

    def deadlocked_expire(session: Session) -> int:
        calls.append(session)
        raise OperationalError('SELECT 1', {}, pg_errors.DeadlockDetected())

    monkeypatch.setattr(tasks, 'get_session_factory', unbound_factory)
    monkeypatch.setattr(tasks, 'expire_reservations', deadlocked_expire)

    with pytest.raises(OperationalError):
        tasks.expire_reservations_task()
    assert len(calls) == TRANSIENT_RETRY_ATTEMPTS
