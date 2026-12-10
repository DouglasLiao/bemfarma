"""Celery tasks declared with @shared_task and the Celery beat schedule."""

import ast
from collections.abc import Sequence
from dataclasses import dataclass

from bemfarma.architecture.constants import (
    SHARED_TASK_DECORATOR,
    TASKS_FILE,
    Confidence,
    EdgeType,
    Layer,
    NodeType,
)
from bemfarma.architecture.discovery import Discovery, schedule_id, task_id
from bemfarma.architecture.python_ast import CodeIndex, FunctionInfo, ModuleAnalysis
from bemfarma.architecture.schema import Edge, JsonObject, Node

CELERY_MODULE = 'config.celery'
BEAT_SCHEDULE_KEYWORD = 'beat_schedule'
SETTINGS_NAME = 'settings'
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


@dataclass(frozen=True)
class ScheduleEntry:
    name: str
    task: str
    interval: str | None
    line: int


def _interval_variable(expression: ast.expr) -> str | None:
    """Environment variable behind `timedelta(seconds=settings.<field>)`, not its value.

    Values come from the environment, so publishing them would make the graph machine-dependent.
    """
    for node in ast.walk(expression):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == SETTINGS_NAME
        ):
            return node.attr.upper()
    return ast.unparse(expression)


def _beat_schedule(analysis: ModuleAnalysis | None, index: CodeIndex) -> list[ScheduleEntry]:
    """Entries of the `beat_schedule=` mapping that the Celery app module configures."""
    if analysis is None:
        return []
    entries: list[ScheduleEntry] = []
    for node in ast.walk(analysis.tree):
        if not isinstance(node, ast.keyword) or node.arg != BEAT_SCHEDULE_KEYWORD:
            continue
        if not isinstance(node.value, ast.Dict):
            continue
        for key, value in zip(node.value.keys, node.value.values, strict=True):
            if not isinstance(key, ast.Constant) or not isinstance(value, ast.Dict):
                continue
            task: str | None = None
            interval: str | None = None
            for entry_key, entry_value in zip(value.keys, value.values, strict=True):
                if not isinstance(entry_key, ast.Constant):
                    continue
                if entry_key.value == SCHEDULE_TASK_KEY:
                    qualified = analysis.qualify_expression(entry_value)
                    literal = entry_value.value if isinstance(entry_value, ast.Constant) else None
                    task = index.string_constant(qualified) if qualified else str(literal or '')
                elif entry_key.value == SCHEDULE_INTERVAL_KEY:
                    interval = _interval_variable(entry_value)
            entries.append(ScheduleEntry(str(key.value), task or '', interval, key.lineno))
    return sorted(entries, key=lambda entry: entry.name)


class TaskCollector:
    def __init__(self, discovery: Discovery, apps: Sequence[tuple[str, str]]) -> None:
        """`apps` holds (package, group) pairs of the packages whose tasks.py is scanned."""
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
        celery_analysis = self.discovery.index.module(CELERY_MODULE)
        for entry in _beat_schedule(celery_analysis, self.discovery.index):
            name, task = entry.name, entry.task
            metadata: JsonObject = {'task': task, 'schedule': entry.interval}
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
                            celery_analysis.path, entry.line, BEAT_SCHEDULE_KEYWORD
                        )
                        if celery_analysis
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
