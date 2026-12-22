"""Request ID propagation to log records and responses; a minimal app, no database."""

import json
import logging
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from bemfarma.platform.http.constants import REQUEST_ID_HEADER
from bemfarma.platform.http.handlers import register_exception_handlers
from bemfarma.platform.http.middleware import log_requests
from bemfarma.platform.logging import JsonFormatter, RequestIdFilter, request_id_context

DOMAIN_EVENT_URL = '/domain-event'
FAILING_URL = '/failing'
DOMAIN_EVENT = 'tests.domain_event'
INCOMING_REQUEST_ID = 'synthetic-request-id-0001'
TEST_LOGGER_NAME = 'bemfarma.tests.request_id'


class RecordCollector(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def collector() -> Iterator[RecordCollector]:
    """Collect records from the test and HTTP loggers through the filter `configure_logging` installs."""
    handler = RecordCollector()
    handler.addFilter(RequestIdFilter())
    loggers = [logging.getLogger(TEST_LOGGER_NAME), logging.getLogger('bemfarma.platform.http')]
    previous_levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    yield handler
    for logger, level in zip(loggers, previous_levels, strict=True):
        logger.removeHandler(handler)
        logger.setLevel(level)


def build_app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.middleware('http')(log_requests)

    @app.get(DOMAIN_EVENT_URL)
    def emit_domain_event() -> dict[str, str]:
        logging.getLogger(TEST_LOGGER_NAME).info(DOMAIN_EVENT)
        return {}

    @app.get(FAILING_URL)
    def fail() -> dict[str, str]:
        raise RuntimeError('synthetic unexpected failure')

    return app


def test_records_emitted_inside_a_request_carry_its_id(collector: RecordCollector) -> None:
    with TestClient(build_app()) as client:
        response = client.get(DOMAIN_EVENT_URL, headers={REQUEST_ID_HEADER: INCOMING_REQUEST_ID})

    assert response.headers[REQUEST_ID_HEADER] == INCOMING_REQUEST_ID
    domain_records = [record for record in collector.records if record.getMessage() == DOMAIN_EVENT]
    assert len(domain_records) == 1
    assert getattr(domain_records[0], 'request_id', None) == INCOMING_REQUEST_ID
    assert json.loads(JsonFormatter().format(domain_records[0]))['request_id'] == INCOMING_REQUEST_ID
    assert request_id_context.get() is None


def test_unexpected_errors_answer_500_with_the_request_id(collector: RecordCollector) -> None:
    with TestClient(build_app()) as client:
        response = client.get(FAILING_URL, headers={REQUEST_ID_HEADER: INCOMING_REQUEST_ID})

    assert response.status_code == 500
    assert response.headers[REQUEST_ID_HEADER] == INCOMING_REQUEST_ID
    assert response.json() == {'detail': 'error.internal'}
    error_records = [r for r in collector.records if r.getMessage() == 'http.unhandled_exception']
    assert [getattr(r, 'request_id', None) for r in error_records] == [INCOMING_REQUEST_ID]
    completed = [r for r in collector.records if r.getMessage() == 'http.request_completed']
    assert [getattr(r, 'status_code', None) for r in completed] == [500]


def test_generated_request_id_reaches_the_500_response() -> None:
    with TestClient(build_app()) as client:
        response = client.get(FAILING_URL)

    assert response.status_code == 500
    assert response.headers[REQUEST_ID_HEADER]


def test_records_outside_a_request_are_unchanged() -> None:
    record = logging.LogRecord(TEST_LOGGER_NAME, logging.INFO, __file__, 0, DOMAIN_EVENT, None, None)

    assert RequestIdFilter().filter(record)
    assert 'request_id' not in json.loads(JsonFormatter().format(record))
