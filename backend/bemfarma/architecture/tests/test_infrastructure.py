"""The infrastructure collector reads code and Compose, never environment values (ADR 0014)."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from bemfarma.architecture.constants import Confidence, NodeType
from bemfarma.architecture.discovery import CELERY_BROKER_ID
from bemfarma.architecture.generator import generate_graph, render_graph
from bemfarma.architecture.schema import JsonObject
from config.environment import BACKEND_DIR, get_settings

REDIS_URL_VARIABLE = 'REDIS_URL'
OTHER_BROKER_URL = 'amqp://synthetic-user@synthetic-broker:5672/synthetic'


@pytest.fixture
def fresh_settings() -> Iterator[None]:
    """Settings are cached; clear them around a test that changes the environment."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _broker(graph: JsonObject) -> JsonObject:
    nodes = graph['nodes']
    assert isinstance(nodes, list)
    for node in nodes:
        if isinstance(node, dict) and node['id'] == CELERY_BROKER_ID:
            return node
    raise AssertionError(f'{CELERY_BROKER_ID} is missing from the graph')


def test_broker_does_not_depend_on_the_environment(
    repo_root: Path, monkeypatch: pytest.MonkeyPatch, fresh_settings: None
) -> None:
    baseline = generate_graph(repo_root=repo_root, backend_dir=BACKEND_DIR)

    monkeypatch.setenv(REDIS_URL_VARIABLE, OTHER_BROKER_URL)
    get_settings.cache_clear()
    assert get_settings().redis_url == OTHER_BROKER_URL
    changed = generate_graph(repo_root=repo_root, backend_dir=BACKEND_DIR)

    broker = _broker(changed)
    assert broker == _broker(baseline)
    assert broker['type'] == NodeType.QUEUE.value
    assert broker['label'] == 'Celery broker (redis)'
    assert broker['confidence'] == Confidence.INFERRED.value
    rendered = render_graph(changed)
    assert rendered == render_graph(baseline)
    assert 'amqp' not in rendered
    assert 'synthetic-broker' not in rendered


def test_broker_is_absent_without_a_redis_service(repo_root: Path) -> None:
    compose = repo_root / 'compose.yaml'
    text = compose.read_text(encoding='utf-8')
    compose.write_text(text.replace('image: redis:8-bookworm', 'image: rabbitmq:4'), encoding='utf-8')

    nodes = generate_graph(repo_root=repo_root, backend_dir=BACKEND_DIR)['nodes']

    assert isinstance(nodes, list)
    assert all(isinstance(node, dict) and node['id'] != CELERY_BROKER_ID for node in nodes)
