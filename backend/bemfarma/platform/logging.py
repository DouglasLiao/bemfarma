"""Structured JSON log formatting shared by every process (web, worker, beat).

Log an event name as the message and pass opaque identifiers through `extra`, for example
`logger.info('inventory.reservation_released', extra={'reservation_id': str(reservation_id)})`.
Never log complete sensitive payloads (CPF, addresses, prescriptions).
"""

import json
import logging
import logging.config
from datetime import UTC, datetime

STANDARD_RECORD_ATTRIBUTES = frozenset(
    logging.LogRecord('', logging.INFO, '', 0, '', None, None).__dict__
) | {'message', 'asctime', 'taskName'}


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
            'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'json'}},
            'root': {'handlers': ['console'], 'level': level},
            'loggers': {
                name: {'handlers': ['console'], 'level': level, 'propagate': False}
                for name in ('bemfarma', *framework_loggers)
            },
        }
    )
