"""Databases, the Celery broker, and Docker Compose services.

Only database drivers, URL schemes, image names, and service topology are read. Environment values,
hosts, ports, and credentials never enter the graph.
"""

import ast
import importlib
import re
from collections.abc import Sequence
from pathlib import Path

import yaml

from bemfarma.architecture.constants import (
    CELERY_APP_MODULE,
    CELERY_BEAT_COMMAND,
    CELERY_COMMAND,
    CELERY_WORKER_COMMAND,
    COMPOSE_FILE,
    EVENT_CONTRACTS_SETTING,
    INFRASTRUCTURE_GROUP,
    KAFKA_CLIENT_PACKAGES,
    KAFKA_IMAGE_PREFIX,
    POSTGRES_DRIVER_PREFIX,
    POSTGRES_IMAGE_PREFIX,
    REDIS_BROKER_SCHEME,
    REDIS_IMAGE_PREFIX,
    TASK_INCLUDE_KEYWORD,
    Confidence,
    EdgeType,
    GroupKind,
    ImplementationStatus,
    Layer,
    NodeType,
)
from bemfarma.architecture.discovery import (
    CELERY_BROKER_ID,
    Discovery,
    container_id,
    context_id,
    context_label,
    database_id,
    event_id,
)
from bemfarma.architecture.python_ast import ModuleAnalysis
from bemfarma.architecture.schema import Edge, Group, JsonObject, JsonValue, Node, SourceRef
from bemfarma.platform.messaging.constants import DEAD_LETTER_SUFFIX
from bemfarma.platform.messaging.contracts import topic_for

SETTINGS_MODULE = 'config.environment'
CONSTANTS_MODULE = 'config.constants'
DATABASE_DRIVER_CONSTANT = 'config.environment.DATABASE_DRIVER'
BACKEND_PACKAGE_DIR = 'bemfarma'
KAFKA_SETTING = 'kafka_bootstrap_servers'
BROKER_SETTING = 'redis_url'
DATABASE_SETTING = 'postgres_host'
DATABASE_ALIAS = 'default'


class ComposeService:
    def __init__(self, name: str, definition: dict[str, object], line: int | None) -> None:
        self.name = name
        self.line = line
        image = definition.get('image')
        self.image = str(image) if isinstance(image, str) else None
        build = definition.get('build')
        context = build.get('context') if isinstance(build, dict) else build
        self.build_context = str(context) if isinstance(context, str) else None
        command = definition.get('command')
        if isinstance(command, list):
            self.command = [str(part) for part in command]
        elif isinstance(command, str):
            self.command = command.split()
        else:
            self.command = []
        depends_on = definition.get('depends_on')
        if isinstance(depends_on, dict):
            self.depends_on = sorted(str(key) for key in depends_on)
        elif isinstance(depends_on, list):
            self.depends_on = sorted(str(item) for item in depends_on)
        else:
            self.depends_on = []

    @property
    def celery_role(self) -> str | None:
        if self.command[:1] != [CELERY_COMMAND]:
            return None
        for role in (CELERY_WORKER_COMMAND, CELERY_BEAT_COMMAND):
            if role in self.command:
                return role
        return None

    def image_starts_with(self, prefix: str) -> bool:
        return bool(self.image and self.image.startswith(prefix))


def _setting_line(discovery: Discovery, name: str, module: str = SETTINGS_MODULE) -> SourceRef | None:
    """Where a settings field (or a module constant) is declared."""
    analysis = discovery.index.module(module)
    if analysis is None:
        return None
    for node in ast.walk(analysis.tree):
        if isinstance(node, ast.Assign | ast.AnnAssign):
            targets: Sequence[ast.expr] = node.targets if isinstance(node, ast.Assign) else [node.target]
            if has_target_named(targets, name):
                return discovery.locator.backend_ref(analysis.path, node.lineno, name)
    return discovery.locator.backend_ref(analysis.path)


def has_target_named(targets: Sequence[ast.expr], name: str) -> bool:
    for target in targets:
        if isinstance(target, ast.Name) and target.id == name:
            return True
    return False


class InfrastructureCollector:
    def __init__(self, discovery: Discovery) -> None:
        self.discovery = discovery

    def collect(self) -> None:
        self.discovery.builder.add_group(
            Group(
                id=INFRASTRUCTURE_GROUP,
                label='Infrastructure',
                kind=GroupKind.INFRASTRUCTURE,
                status=ImplementationStatus.IMPLEMENTED,
            )
        )
        engines = self._collect_databases()
        services = self._load_compose()
        broker_scheme = self._collect_broker(services)
        kafka_used = bool(self.discovery.kafka_clients) or self._kafka_client_imported()
        for service in services:
            self._add_container(service, kafka_used)
        self._link_containers(services, engines, broker_scheme)
        self._link_kafka_clients(services)
        self._collect_events(services)

    # Settings ------------------------------------------------------------------------------

    def _collect_databases(self) -> dict[str, str]:
        engines: dict[str, str] = {}
        source = _setting_line(self.discovery, DATABASE_SETTING)
        for alias in (DATABASE_ALIAS,):
            engine = self.discovery.index.string_constant(DATABASE_DRIVER_CONSTANT) or ''
            engines[alias] = engine
            schemas = sorted(
                {
                    str(node.metadata.get('schema'))
                    for node in self.discovery.builder.nodes()
                    if node.type == NodeType.MODEL and node.metadata.get('schema')
                }
            )
            label = 'PostgreSQL' if engine.startswith(POSTGRES_DRIVER_PREFIX) else engine
            self.discovery.builder.add_node(
                Node(
                    id=database_id(alias),
                    type=NodeType.DATABASE,
                    layer=Layer.DATA,
                    label=f'{label} ({alias})',
                    group=INFRASTRUCTURE_GROUP,
                    description='SQLAlchemy engine of the API, workers, and migrations.',
                    confidence=Confidence.VERIFIED,
                    source=source,
                    metadata={'alias': alias, 'engine': engine, 'schemas': list[JsonValue](schemas)},
                )
            )
        return engines

    def _collect_broker(self, services: list[ComposeService]) -> str | None:
        """The Celery broker is the Redis service that the Celery containers depend on in Compose.

        `REDIS_URL` is an environment value and is never read, so the scheme is the one of Celery's
        Redis transport and the graph does not change with the environment.
        """
        celery_dependencies = {
            dependency
            for service in services
            if service.celery_role is not None
            for dependency in service.depends_on
        }
        if not any(
            service.name in celery_dependencies and service.image_starts_with(REDIS_IMAGE_PREFIX)
            for service in services
        ):
            return None
        scheme = REDIS_BROKER_SCHEME
        self.discovery.builder.add_node(
            Node(
                id=CELERY_BROKER_ID,
                type=NodeType.QUEUE,
                layer=Layer.INFRASTRUCTURE,
                label=f'Celery broker ({scheme})',
                group=INFRASTRUCTURE_GROUP,
                description='Message broker of the Celery worker and beat.',
                confidence=Confidence.INFERRED,
                source=_setting_line(self.discovery, BROKER_SETTING),
                metadata={'scheme': scheme, 'setting': BROKER_SETTING},
            )
        )
        return scheme

    def _kafka_client_imported(self) -> bool:
        package_dir = self.discovery.locator.backend_dir / BACKEND_PACKAGE_DIR
        for path in sorted(package_dir.rglob('*.py')):
            analysis = self.discovery.index.module_for_path(path)
            if analysis is None:
                continue
            for imported in analysis.imported_modules:
                if imported.split('.', 1)[0] in KAFKA_CLIENT_PACKAGES:
                    return True
        return False

    # Docker Compose --------------------------------------------------------------------------

    def _load_compose(self) -> list[ComposeService]:
        path: Path = self.discovery.locator.repo_root / COMPOSE_FILE
        text = path.read_text(encoding='utf-8')
        document = yaml.safe_load(text)
        raw_services = document.get('services', {}) if isinstance(document, dict) else {}
        services: list[ComposeService] = []
        for name in sorted(raw_services):
            definition = raw_services[name]
            match = re.search(rf'^  {re.escape(str(name))}:\s*$', text, flags=re.MULTILINE)
            line = text.count('\n', 0, match.start()) + 1 if match else None
            services.append(
                ComposeService(str(name), definition if isinstance(definition, dict) else {}, line)
            )
        return services

    def _add_container(self, service: ComposeService, kafka_used: bool) -> None:
        metadata: JsonObject = {
            'image': service.image,
            'buildContext': service.build_context,
            'celeryRole': service.celery_role,
            'dependsOn': list[JsonValue](service.depends_on),
        }
        description = None
        if service.image_starts_with(KAFKA_IMAGE_PREFIX):
            status = ImplementationStatus.IN_USE if kafka_used else ImplementationStatus.CONFIGURED_UNUSED
            metadata['status'] = status.value
            metadata['setting'] = KAFKA_SETTING.upper()
            if not kafka_used:
                description = (
                    'Configured in Compose and settings; no Kafka client is imported by the backend.'
                )
        self.discovery.builder.add_node(
            Node(
                id=container_id(service.name),
                type=NodeType.CONTAINER,
                layer=Layer.INFRASTRUCTURE,
                label=service.name,
                group=INFRASTRUCTURE_GROUP,
                description=description,
                confidence=Confidence.VERIFIED,
                source=self.discovery.locator.repo_ref(
                    self.discovery.locator.repo_root / COMPOSE_FILE, service.line, service.name
                ),
                metadata=metadata,
            )
        )

    def _link_containers(
        self, services: list[ComposeService], engines: dict[str, str], broker_scheme: str | None
    ) -> None:
        builder = self.discovery.builder
        compose_ref = self.discovery.locator.repo_ref(self.discovery.locator.repo_root / COMPOSE_FILE)
        autodiscovers = self._celery_autodiscovers()
        tasks = sorted(node.id for node in builder.nodes() if node.type == NodeType.TASK)
        schedules = sorted(node.id for node in builder.nodes() if node.type == NodeType.SCHEDULED_JOB)
        for service in services:
            source = container_id(service.name)
            for dependency in service.depends_on:
                builder.add_edge(
                    Edge(
                        source=source,
                        target=container_id(dependency),
                        type=EdgeType.DEPENDS_ON,
                        confidence=Confidence.VERIFIED,
                        evidence=compose_ref,
                    )
                )
            if service.image_starts_with(POSTGRES_IMAGE_PREFIX):
                for alias, engine in engines.items():
                    if engine.startswith(POSTGRES_DRIVER_PREFIX):
                        builder.add_edge(
                            Edge(
                                source=database_id(alias),
                                target=source,
                                type=EdgeType.CONNECTS_TO,
                                label='driver matches image',
                                confidence=Confidence.INFERRED,
                            )
                        )
            if (
                broker_scheme
                and service.image_starts_with(REDIS_IMAGE_PREFIX)
                and broker_scheme.startswith(REDIS_IMAGE_PREFIX)
            ):
                builder.add_edge(
                    Edge(
                        source=CELERY_BROKER_ID,
                        target=source,
                        type=EdgeType.CONNECTS_TO,
                        label='URL scheme matches image',
                        confidence=Confidence.INFERRED,
                    )
                )
            role = service.celery_role
            if role is None or broker_scheme is None:
                continue
            if role == CELERY_WORKER_COMMAND:
                builder.add_edge(
                    Edge(
                        source=source,
                        target=CELERY_BROKER_ID,
                        type=EdgeType.CONSUMES,
                        confidence=Confidence.VERIFIED,
                        evidence=compose_ref,
                    )
                )
                for task in tasks if autodiscovers else []:
                    builder.add_edge(
                        Edge(
                            source=source,
                            target=task,
                            type=EdgeType.EXECUTES,
                            confidence=Confidence.VERIFIED,
                            evidence=autodiscovers,
                        )
                    )
            else:
                builder.add_edge(
                    Edge(
                        source=source,
                        target=CELERY_BROKER_ID,
                        type=EdgeType.PUBLISHES,
                        confidence=Confidence.VERIFIED,
                        evidence=compose_ref,
                    )
                )
                for schedule in schedules:
                    builder.add_edge(
                        Edge(
                            source=source,
                            target=schedule,
                            type=EdgeType.EXECUTES,
                            confidence=Confidence.VERIFIED,
                            evidence=compose_ref,
                        )
                    )

    def _link_kafka_clients(self, services: list[ComposeService]) -> None:
        for service in services:
            if not service.image_starts_with(KAFKA_IMAGE_PREFIX):
                continue
            for client in sorted(self.discovery.kafka_clients):
                self.discovery.builder.add_edge(
                    Edge(
                        source=client,
                        target=container_id(service.name),
                        type=EdgeType.CONNECTS_TO,
                        label='Kafka client import',
                        confidence=Confidence.INFERRED,
                    )
                )

    def _collect_events(self, services: list[ComposeService]) -> None:
        """Event contracts of the assembly, attributed to the context whose constants declare them."""
        constants_module = importlib.import_module(CONSTANTS_MODULE)
        analysis = self.discovery.index.module(CONSTANTS_MODULE)
        if analysis is None:
            return
        source = _setting_line(self.discovery, EVENT_CONTRACTS_SETTING, CONSTANTS_MODULE)
        kafka_containers = [
            container_id(service.name)
            for service in services
            if service.image_starts_with(KAFKA_IMAGE_PREFIX)
        ]
        for local_name, qualified in self._event_contract_sources(analysis):
            contracts = getattr(constants_module, local_name, ())
            publisher = context_label(qualified)
            for event_type, version in contracts:
                node_id = event_id(str(event_type), int(version))
                topic = topic_for(str(event_type), int(version))
                self.discovery.builder.add_node(
                    Node(
                        id=node_id,
                        type=NodeType.EVENT,
                        layer=Layer.DOMAIN,
                        label=f'{event_type} v{version}',
                        group=publisher,
                        description='Versioned domain event published through the transactional outbox.',
                        confidence=Confidence.VERIFIED,
                        source=source,
                        metadata={
                            'eventType': str(event_type),
                            'version': int(version),
                            'topic': topic,
                            'deadLetterTopic': f'{topic}{DEAD_LETTER_SUFFIX}',
                            'declaredIn': qualified,
                        },
                    )
                )
                if publisher:
                    self.discovery.builder.add_edge(
                        Edge(
                            source=context_id(publisher),
                            target=node_id,
                            type=EdgeType.PUBLISHES,
                            confidence=Confidence.VERIFIED,
                            evidence=source,
                        )
                    )
                for kafka in kafka_containers:
                    self.discovery.builder.add_edge(
                        Edge(
                            source=node_id,
                            target=kafka,
                            type=EdgeType.ROUTES_TO,
                            label=topic,
                            confidence=Confidence.INFERRED,
                        )
                    )

    @staticmethod
    def _event_contract_sources(analysis: ModuleAnalysis) -> list[tuple[str, str]]:
        """`MESSAGING_EVENT_CONTRACTS = [*NAME, ...]` -> [(NAME, qualified origin of NAME)]."""
        found: list[tuple[str, str]] = []
        for node in analysis.tree.body:
            if not isinstance(node, ast.Assign) or not has_target_named(
                node.targets, EVENT_CONTRACTS_SETTING
            ):
                continue
            if not isinstance(node.value, ast.List | ast.Tuple):
                continue
            for element in node.value.elts:
                if isinstance(element, ast.Starred) and isinstance(element.value, ast.Name):
                    qualified = analysis.qualify(element.value.id)
                    if qualified:
                        found.append((element.value.id, qualified))
        return found

    def _celery_autodiscovers(self) -> SourceRef | None:
        """Where the Celery app lists its task modules (`Celery(..., include=[...])`)."""
        analysis = self.discovery.index.module(CELERY_APP_MODULE)
        if analysis is None:
            return None
        for node in ast.walk(analysis.tree):
            if isinstance(node, ast.keyword) and node.arg == TASK_INCLUDE_KEYWORD:
                return self.discovery.locator.backend_ref(
                    analysis.path, node.value.lineno, TASK_INCLUDE_KEYWORD
                )
        return None
