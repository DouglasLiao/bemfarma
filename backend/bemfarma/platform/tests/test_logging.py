"""`configure_logging` installs the request ID filter on the JSON console handler."""

import logging
from collections.abc import Iterator

import pytest

from bemfarma.platform.logging import JsonFormatter, RequestIdFilter, configure_logging


@pytest.fixture
def restored_root_handlers() -> Iterator[None]:
    root = logging.getLogger()
    previous = list(root.handlers)
    yield
    root.handlers = previous


@pytest.mark.usefixtures('restored_root_handlers')
def test_console_handler_formats_json_and_adds_the_request_id() -> None:
    configure_logging('INFO')

    console = [h for h in logging.getLogger().handlers if isinstance(h.formatter, JsonFormatter)]
    assert len(console) == 1
    assert any(isinstance(f, RequestIdFilter) for f in console[0].filters)
