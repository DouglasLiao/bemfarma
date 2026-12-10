"""Runs the collectors and returns a validated, deterministic architecture graph."""

import json
import logging
import tomllib
from pathlib import Path

from bemfarma.architecture.collectors.contexts import ContextCollector
from bemfarma.architecture.collectors.frontend import FrontendCollector
from bemfarma.architecture.collectors.infrastructure import InfrastructureCollector
from bemfarma.architecture.collectors.routes import RouteCollector
from bemfarma.architecture.collectors.tasks import TaskCollector
from bemfarma.architecture.constants import (
    BACKEND_PYPROJECT,
    DEPENDENCY_NAME_PATTERN,
    FRONTEND_PACKAGE_JSON,
    JAVASCRIPT_FRAMEWORKS,
    PLATFORM_GROUP,
    PYTHON_FRAMEWORKS,
    SECRET_SETTING_NAMES,
)
from bemfarma.architecture.discovery import Discovery
from bemfarma.architecture.python_ast import CodeIndex
from bemfarma.architecture.schema import JsonObject
from bemfarma.architecture.sources import SourceLocator
from bemfarma.architecture.validation import GraphValidationError, validate_graph
from config.app import create_app
from config.constants import CONTEXT_PACKAGES, PLATFORM_PACKAGES
from config.environment import get_settings

logger = logging.getLogger(__name__)


def configured_secret_values() -> list[str]:
    """Setting values that must never be published, used only to check the output."""
    settings = get_settings().model_dump()
    values = [str(settings.get(name) or '') for name in SECRET_SETTING_NAMES]
    return [value for value in values if value]


def _detect_stack(discovery: Discovery) -> None:
    locator = discovery.locator
    pyproject = tomllib.loads((locator.backend_dir / BACKEND_PYPROJECT).read_text(encoding='utf-8'))
    project = pyproject.get('project', {})
    languages = discovery.builder.stack['languages']
    frameworks = discovery.builder.stack['frameworks']
    languages.append(f'Python {project.get("requires-python", "")}'.strip())
    for requirement in project.get('dependencies', []):
        match = DEPENDENCY_NAME_PATTERN.match(str(requirement))
        if match and match.group(1).lower() in PYTHON_FRAMEWORKS:
            frameworks.append(f'{PYTHON_FRAMEWORKS[match.group(1).lower()]} {match.group(2)}'.strip())
    package = json.loads((locator.repo_root / FRONTEND_PACKAGE_JSON).read_text(encoding='utf-8'))
    dependencies = {**package.get('dependencies', {}), **package.get('devDependencies', {})}
    if 'typescript' in dependencies:
        languages.append(f'TypeScript {dependencies["typescript"]}')
    for name, label in JAVASCRIPT_FRAMEWORKS.items():
        if name in dependencies:
            frameworks.append(f'{label} {dependencies[name]}')


def generate_graph(*, repo_root: Path, backend_dir: Path) -> JsonObject:
    """Discover the architecture statically and return the validated graph."""
    locator = SourceLocator(repo_root=repo_root, backend_dir=backend_dir)
    locator.require_layout()
    discovery = Discovery(locator=locator, index=CodeIndex(locator))
    contexts = list(CONTEXT_PACKAGES)
    platform_apps = sorted(PLATFORM_PACKAGES)
    _detect_stack(discovery)

    context_collector = ContextCollector(discovery, contexts, platform_apps)
    context_collector.collect()
    task_collector = TaskCollector(
        discovery,
        [
            *((context, context.rsplit('.', 1)[1]) for context in contexts),
            *((app, PLATFORM_GROUP) for app in platform_apps),
        ],
    )
    task_collector.collect()
    RouteCollector(discovery, create_app(get_settings())).collect()
    InfrastructureCollector(discovery).collect()
    FrontendCollector(discovery).collect()
    context_collector.link()
    task_collector.link()

    graph = discovery.builder.build()
    issues = validate_graph(graph, locator, configured_secret_values())
    if issues:
        raise GraphValidationError(issues)
    stats = graph.get('stats')
    logger.info(
        'architecture.graph_generated',
        extra={'stats': stats if isinstance(stats, dict) else {}},
    )
    return graph


def render_graph(graph: JsonObject) -> str:
    """Stable text form: the committed file must only change when the architecture changes."""
    return json.dumps(graph, indent=2, ensure_ascii=False) + '\n'
