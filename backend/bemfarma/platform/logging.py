"""Structured JSON log formatting shared by every process (web, worker, beat).

Log an event name as the message and pass opaque identifiers through `extra`, for example
`logger.info('inventory.reservation_released', extra={'reservation_id': str(reservation_id)})`.
Never log complete sensitive payloads (CPF, addresses, prescriptions).

Records emitted while an HTTP request is handled carry its `request_id` (set by the request
middleware through `request_id_context`), so domain and error logs correlate with the request.
"""

import json
import logging
import logging.config
from contextvars import ContextVar
from datetime import UTC, datetime

REQUEST_ID_ATTRIBUTE = 'request_id'

# The correlation ID of the request being handled; `None` outside a request (tasks, consumers).
request_id_context: ContextVar[str | None] = ContextVar('request_id', default=None)

STANDARD_RECORD_ATTRIBUTES = frozenset(
    logging.LogRecord('', logging.INFO, '', 0, '', None, None).__dict__
) | {'message', 'asctime', 'taskName'}


class RequestIdFilter(logging.Filter):
    """Add the current request's `request_id` to every record, keeping one passed in `extra`."""

    def filter(self, record: logging.LogRecord) -> bool:
        request_id = request_id_context.get()
        if request_id is not None and not hasattr(record, REQUEST_ID_ATTRIBUTE):
            setattr(record, REQUEST_ID_ATTRIBUTE, request_id)
        return True


class JsonFormatter(logging.Formatter):
    """Render a log record as one JSON object, including fields passed through `extra`."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            'timestamp': datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'event': record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in STANDARD_RECORD_ATTRIBUTES and not key.startswith('_'):
                payload[key] = value
        if record.exc_info:
            payload['exception'] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str, framework_loggers: tuple[str, ...] = ()) -> None:
    """Send every record through one JSON console handler; called by every process entry point."""
    logging.config.dictConfig(
        {
            'version': 1,
            'disable_existing_loggers': False,
            'formatters': {'json': {'()': f'{__name__}.JsonFormatter'}},
            'filters': {'request_id': {'()': f'{__name__}.RequestIdFilter'}},
            'handlers': {
                'console': {'class': 'logging.StreamHandler', 'formatter': 'json', 'filters': ['request_id']}
            },
            'root': {'handlers': ['console'], 'level': level},
            'loggers': {
                name: {'handlers': ['console'], 'level': level, 'propagate': False}
                for name in ('bemfarma', *framework_loggers)
            },
        }
    )
