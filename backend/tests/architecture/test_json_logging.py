import json
import logging

from bemfarma.platform.logging import JsonFormatter


def test_json_formatter_includes_event_and_extra_fields() -> None:
    record = logging.LogRecord('bemfarma.test', logging.INFO, __file__, 1, 'inventory.event', None, None)
    record.reservation_id = 'abc'

    payload = json.loads(JsonFormatter().format(record))

    assert payload['event'] == 'inventory.event'
    assert payload['level'] == 'INFO'
    assert payload['reservation_id'] == 'abc'
    assert 'msg' not in payload
