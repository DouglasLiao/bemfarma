"""Run competing inventory commands at one barrier, one database session per thread."""

import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from bemfarma.modules.inventory.exceptions import InventoryError
from bemfarma.modules.inventory.tests.constants import BARRIER_TIMEOUT_SECONDS, RESULT_TIMEOUT_SECONDS
from bemfarma.platform.database import SessionFactory


def run_at_barrier[R](
    factory: SessionFactory, calls: Sequence[Callable[[Session], R]]
) -> list[R | InventoryError]:
    """Release every call at the same moment; return each result or its inventory error."""
    barrier = threading.Barrier(len(calls), timeout=BARRIER_TIMEOUT_SECONDS)

    def attempt(call: Callable[[Session], R]) -> R | InventoryError:
        with factory() as session:
            barrier.wait()
            try:
                return call(session)
            except InventoryError as error:
                return error

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(attempt, call) for call in calls]
        return [future.result(timeout=RESULT_TIMEOUT_SECONDS) for future in futures]
