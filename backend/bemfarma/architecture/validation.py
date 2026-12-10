"""Integrity and safety checks of a rendered graph, run before it is written."""

import json
from collections.abc import Iterable
from dataclasses import dataclass

from bemfarma.architecture.constants import MINIMUM_SECRET_LENGTH, SECRET_PATTERNS
from bemfarma.architecture.schema import JsonObject, JsonValue
from bemfarma.architecture.sources import SourceLocator


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str


class GraphValidationError(ValueError):
    def __init__(self, issues: list[ValidationIssue]) -> None:
        self.issues = issues
        summary = '; '.join(f'{issue.code}: {issue.message}' for issue in issues[:10])
        super().__init__(f'Architecture graph failed validation ({len(issues)} issues): {summary}')


def _objects(value: JsonValue) -> list[JsonObject]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _source_files(item: JsonObject) -> list[str]:
    files: list[str] = []
    for key in ('source', 'evidence'):
        reference = item.get(key)
        if isinstance(reference, dict) and isinstance(reference.get('file'), str):
            files.append(str(reference['file']))
    return files


def validate_graph(
    graph: JsonObject, locator: SourceLocator, forbidden_values: Iterable[str] = ()
) -> list[ValidationIssue]:
    """Return every problem found; an empty list means the graph can be published."""
    issues: list[ValidationIssue] = []
    nodes = _objects(graph.get('nodes'))
    edges = _objects(graph.get('edges'))
    groups = {str(group.get('id')) for group in _objects(graph.get('groups'))}

    node_ids: set[str] = set()
    for node in nodes:
        node_id = str(node.get('id'))
        if node_id in node_ids:
            issues.append(ValidationIssue('duplicate_node', node_id))
        node_ids.add(node_id)
        group = node.get('group')
        if group is not None and str(group) not in groups:
            issues.append(ValidationIssue('unknown_group', f'{node_id} -> {group}'))

    edge_ids: set[str] = set()
    for edge in edges:
        edge_id = str(edge.get('id'))
        if edge_id in edge_ids:
            issues.append(ValidationIssue('duplicate_edge', edge_id))
        edge_ids.add(edge_id)
        for end in ('source', 'target'):
            if str(edge.get(end)) not in node_ids:
                issues.append(ValidationIssue('dangling_edge', f'{edge_id} ({end})'))

    for item in [*nodes, *edges]:
        for file in _source_files(item):
            if not locator.exists(file):
                issues.append(ValidationIssue('missing_source', f'{item.get("id")} -> {file}'))

    text = json.dumps(graph, ensure_ascii=False)
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            issues.append(ValidationIssue('secret_pattern', pattern.pattern))
    for value in sorted(set(forbidden_values)):
        if len(value) >= MINIMUM_SECRET_LENGTH and value in text:
            issues.append(ValidationIssue('secret_value', 'a configured secret value appears in the graph'))
    for root in (str(locator.repo_root), str(locator.backend_dir)):
        if len(root) > 1 and f'"{root}' in text:
            issues.append(
                ValidationIssue('absolute_path', 'an absolute filesystem path appears in the graph')
            )
    return issues
