"""Bounded retry of deadlocks and serialization failures; no database connection is needed."""

from collections.abc import Callable

import psycopg
import pytest
from psycopg import errors as pg_errors
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from bemfarma.platform.database import run_with_transient_retry, transient_sqlstate


def driver_error(orig: psycopg.Error) -> OperationalError:
    return OperationalError('SELECT 1', {}, orig)


def failing_then(failures: list[OperationalError], result: int) -> tuple[Callable[[], int], list[int]]:
    """An operation that raises each of `failures` in turn, then returns `result`."""
    calls: list[int] = []

    def operation() -> int:
        calls.append(len(calls) + 1)
        if len(calls) <= len(failures):
            raise failures[len(calls) - 1]
        return result

    return operation, calls


def no_sleep(delays: list[float]) -> Callable[[float], None]:
    return delays.append


def test_transient_sqlstates_are_recognized() -> None:
    assert transient_sqlstate(driver_error(pg_errors.DeadlockDetected())) == '40P01'
    assert transient_sqlstate(driver_error(pg_errors.SerializationFailure())) == '40001'
    assert transient_sqlstate(driver_error(pg_errors.UniqueViolation())) is None
    assert transient_sqlstate(ValueError('not a database error')) is None


def test_retry_succeeds_after_a_deadlock() -> None:
    operation, calls = failing_then([driver_error(pg_errors.DeadlockDetected())], 7)
    delays: list[float] = []

    result = run_with_transient_retry(
        operation,
        session=Session(autobegin=False),
        attempts=3,
        base_delay_seconds=0.01,
        sleep=no_sleep(delays),
    )

    assert result == 7
    assert len(calls) == 2
    assert len(delays) == 1
    assert 0 <= delays[0] <= 0.01


def test_retry_gives_up_after_the_bounded_attempts() -> None:
    failures = [driver_error(pg_errors.SerializationFailure()) for _ in range(5)]
    operation, calls = failing_then(failures, 7)
    delays: list[float] = []

    with pytest.raises(OperationalError) as raised:
        run_with_transient_retry(
            operation,
            session=Session(autobegin=False),
            attempts=3,
            base_delay_seconds=0.01,
            sleep=no_sleep(delays),
        )

    assert raised.value is failures[2]
    assert len(calls) == 3
    assert len(delays) == 2
    assert all(0 <= delay <= 0.01 * 2**index for index, delay in enumerate(delays))


def test_non_transient_errors_are_not_retried() -> None:
    failure = driver_error(pg_errors.UniqueViolation())
    operation, calls = failing_then([failure], 7)

    with pytest.raises(OperationalError) as raised:
        run_with_transient_retry(
            operation,
            session=Session(autobegin=False),
            attempts=3,
            base_delay_seconds=0.01,
            sleep=no_sleep([]),
        )

    assert raised.value is failure
    assert len(calls) == 1


def test_retry_refuses_to_run_inside_an_open_transaction() -> None:
    session = Session(autobegin=False)
    operation, calls = failing_then([], 7)

    with session.begin(), pytest.raises(RuntimeError):
        run_with_transient_retry(operation, session=session, sleep=no_sleep([]))

    assert calls == []


def test_retry_requires_at_least_one_attempt() -> None:
    operation, _ = failing_then([], 7)

    with pytest.raises(ValueError):
        run_with_transient_retry(operation, session=Session(autobegin=False), attempts=0)
