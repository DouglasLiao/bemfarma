from pathlib import Path

from bemfarma.architecture.schema import JsonObject
from bemfarma.architecture.sources import SourceLocator
from bemfarma.architecture.tests.constants import FAKE_SECRET
from bemfarma.architecture.validation import validate_graph
from config.environment import BACKEND_DIR


def _locator(repo_root: Path) -> SourceLocator:
    return SourceLocator(repo_root=repo_root, backend_dir=BACKEND_DIR)


def _node(node_id: str, source: str | None = None) -> JsonObject:
    return {'id': node_id, 'group': None, 'source': {'file': source} if source else None}


def _codes(graph: JsonObject, repo_root: Path, forbidden: tuple[str, ...] = ()) -> set[str]:
    return {issue.code for issue in validate_graph(graph, _locator(repo_root), forbidden)}


def test_a_consistent_graph_has_no_issues(repo_root: Path) -> None:
    graph: JsonObject = {
        'groups': [],
        'nodes': [_node('a', 'backend/pyproject.toml'), _node('b', 'compose.yaml')],
        'edges': [{'id': 'calls:a->b', 'source': 'a', 'target': 'b', 'evidence': None}],
    }

    assert _codes(graph, repo_root) == set()


def test_duplicates_dangling_edges_and_missing_sources_are_reported(repo_root: Path) -> None:
    graph: JsonObject = {
        'groups': [],
        'nodes': [
            _node('a'),
            _node('a'),
            _node('c', 'backend/does_not_exist.py'),
            _node('d', '../etc/passwd'),
        ],
        'edges': [
            {'id': 'calls:a->b', 'source': 'a', 'target': 'b'},
            {'id': 'calls:a->b', 'source': 'a', 'target': 'b'},
        ],
    }

    assert _codes(graph, repo_root) == {'duplicate_node', 'duplicate_edge', 'dangling_edge', 'missing_source'}


def test_secrets_and_absolute_paths_are_reported(repo_root: Path) -> None:
    graph: JsonObject = {
        'groups': [],
        'nodes': [
            {'id': 'a', 'group': None, 'description': 'redis://user:hunter22@cache:6379/0'},
            {'id': 'b', 'group': None, 'description': FAKE_SECRET},
            {'id': 'c', 'group': None, 'description': f'{repo_root}/compose.yaml'},
        ],
        'edges': [],
    }

    assert _codes(graph, repo_root, (FAKE_SECRET,)) == {'secret_pattern', 'secret_value', 'absolute_path'}
