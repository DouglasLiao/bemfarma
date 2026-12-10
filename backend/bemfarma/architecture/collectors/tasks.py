"""Celery tasks declared with @shared_task and the Celery beat schedule."""

import ast
from collections.abc import Sequence

from django.conf import settings

from bemfarma.architecture.constants import (
    SHARED_TASK_DECORATOR,
    TASKS_FILE,
    Confidence,
    EdgeType,
    Layer,
    NodeType,
)
from bemfarma.architecture.discovery import Discovery, schedule_id, task_id
from bemfarma.architecture.python_ast import FunctionInfo, ModuleAnalysis
from bemfarma.architecture.schema import Edge, JsonObject, Node

SETTINGS_MODULE = 'config.settings'
BEAT_SCHEDULE_SETTING = 'CELERY_BEAT_SCHEDULE'
TASK_NAME_KEYWORD = 'name'
SCHEDULE_TASK_KEY = 'task'
SCHEDULE_INTERVAL_KEY = 'schedule'


def _task_name(analysis: ModuleAnalysis, decorators: list[ast.expr], function: str) -> str | None:
    for decorator in decorators:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        qualified = analysis.qualify_expression(target) or ''
        if qualified.rsplit('.', 1)[-1] != SHARED_TASK_DECORATOR:
            continue
        if isinstance(decorator, ast.Call):
            for keyword in decorator.keywords:
                value = keyword.value
                if keyword.arg == TASK_NAME_KEYWORD and isinstance(value, ast.Constant):
                    return str(value.value)
        return f'{analysis.name}.{function}'
    return None


def _string_key_line(analysis: ModuleAnalysis | None, key: str) -> int | None:
    if analysis is None:
        return None
    for node in ast.walk(analysis.tree):
        if isinstance(node, ast.Constant) and node.value == key:
            return node.lineno
    return None


def _declared_intervals(analysis: ModuleAnalysis | None) -> dict[str, str]:
    """Schedule expressions as written in settings (`INVENTORY_EXPIRATION_INTERVAL`), not their values.

    Values come from the environment, so publishing them would make the graph machine-dependent.
    """
    if analysis is None:
        return {}
    declared: dict[str, str] = {}
    for node in analysis.tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Dict):
            continue
        if not [
            target
            for target in node.targets
            if isinstance(target, ast.Name) and target.id == BEAT_SCHEDULE_SETTING
        ]:
            continue
        for key, value in zip(node.value.keys, node.value.values, strict=True):
            if not isinstance(key, ast.Constant) or not isinstance(value, ast.Dict):
                continue
            for entry_key, entry_value in zip(value.keys, value.values, strict=True):
                if isinstance(entry_key, ast.Constant) and entry_key.value == SCHEDULE_INTERVAL_KEY:
                    declared[str(key.value)] = ast.unparse(entry_value)
    return declared


class TaskCollector:
    def __init__(self, discovery: Discovery, apps: Sequence[tuple[str, str]]) -> None:
        """`apps` holds (package, group) pairs of the Django apps whose tasks.py is scanned."""
        self.discovery = discovery
        self.apps = apps
        self.pending: list[tuple[ModuleAnalysis, FunctionInfo, str]] = []

    def collect(self) -> None:
        for package, group in self.apps:
            analysis = self.discovery.index.module(f'{package}.{TASKS_FILE.removesuffix(".py")}')
            if analysis is not None:
                self._collect_tasks(analysis, group)
        self._collect_schedule()

    def _collect_tasks(self, analysis: ModuleAnalysis, label: str) -> None:
        for info in analysis.functions.values():
            name = _task_name(analysis, list(info.node.decorator_list), info.name)
            if name is None:
                continue
            node_id = task_id(name)
            self.discovery.builder.add_node(
                Node(
                    id=node_id,
                    type=NodeType.TASK,
                    layer=Layer.APPLICATION,
                    label=name,
                    group=label,
                    description=info.docstring,
                    confidence=Confidence.VERIFIED,
                    source=self.discovery.locator.backend_ref(analysis.path, info.line, info.name),
                    metadata={'function': info.name, 'framework': 'celery'},
                )
            )
            self.discovery.register(f'{analysis.name}.{info.name}', node_id)
            self.pending.append((analysis, info, node_id))

    def link(self) -> None:
        for analysis, info, node_id in self.pending:
            reached = self.discovery.index.trace_calls(analysis, info, self.discovery.symbols.keys())
            evidence = self.discovery.locator.backend_ref(analysis.path, info.line, info.name)
            for symbol in sorted(self.discovery.callable_symbols(reached)):
                target = self.discovery.symbols[symbol]
                if target != node_id:
                    confidence = Confidence.VERIFIED if reached[symbol] else Confidence.INFERRED
                    self.discovery.builder.add_edge(
                        Edge(
                            source=node_id,
                            target=target,
                            type=EdgeType.CALLS,
                            confidence=confidence,
                            evidence=evidence,
                        )
                    )

    def _collect_schedule(self) -> None:
        schedule = getattr(settings, BEAT_SCHEDULE_SETTING, {})
        settings_analysis = self.discovery.index.module(SETTINGS_MODULE)
        declared = _declared_intervals(settings_analysis)
        for name in sorted(schedule):
            entry = schedule[name]
            task = str(entry.get(SCHEDULE_TASK_KEY, ''))
            metadata: JsonObject = {'task': task, 'schedule': declared.get(name)}
            node_id = schedule_id(name)
            task_node = self.discovery.builder.node(task_id(task))
            task_found = task_node is not None
            metadata['taskFound'] = task_found
            self.discovery.builder.add_node(
                Node(
                    id=node_id,
                    type=NodeType.SCHEDULED_JOB,
                    layer=Layer.APPLICATION,
                    label=name,
                    group=task_node.group if task_node else None,
                    description='Celery beat entry.',
                    confidence=Confidence.VERIFIED,
                    source=(
                        self.discovery.locator.backend_ref(
                            settings_analysis.path,
                            _string_key_line(settings_analysis, name),
                            BEAT_SCHEDULE_SETTING,
                        )
                        if settings_analysis
                        else None
                    ),
                    metadata=metadata,
                )
            )
            if task_found:
                self.discovery.builder.add_edge(
                    Edge(
                        source=node_id,
                        target=task_id(task),
                        type=EdgeType.TRIGGERS,
                        confidence=Confidence.VERIFIED,
                    )
                )
