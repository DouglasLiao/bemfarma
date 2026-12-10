"""Databases, the Celery broker, and Docker Compose services.

Only engines, URL schemes, image names, and service topology are read. Environment values,
hosts, ports, and credentials never enter the graph.
"""

import ast
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from django.conf import settings

from bemfarma.architecture.constants import (
    AUTODISCOVER_CALL,
    CELERY_APP_MODULE,
    CELERY_BEAT_COMMAND,
    CELERY_COMMAND,
    CELERY_WORKER_COMMAND,
    COMPOSE_FILE,
    EVENT_CONTRACTS_SETTING,
    INFRASTRUCTURE_GROUP,
    KAFKA_CLIENT_PACKAGES,
    KAFKA_IMAGE_PREFIX,
    POSTGRES_ENGINE,
    POSTGRES_IMAGE_PREFIX,
    REDIS_IMAGE_PREFIX,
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

SETTINGS_MODULE = 'config.settings'
BACKEND_PACKAGE_DIR = 'bemfarma'
KAFKA_SETTING = 'KAFKA_BOOTSTRAP_SERVERS'
BROKER_SETTING = 'CELERY_BROKER_URL'
DATABASES_SETTING = 'DATABASES'
ENGINE_KEY = 'ENGINE'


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


def _setting_line(discovery: Discovery, name: str) -> SourceRef | None:
    analysis = discovery.index.module(SETTINGS_MODULE)
    if analysis is None:
        return None
    for node in analysis.tree.body:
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
        broker_scheme = self._collect_broker()
        services = self._load_compose()
        kafka_used = bool(self.discovery.kafka_clients) or self._kafka_client_imported()
        for service in services:
            self._add_container(service, kafka_used)
        self._link_containers(services, engines, broker_scheme)
        self._link_kafka_clients(services)
        self._collect_events(services)

    # Django settings -------------------------------------------------------------------------

    def _collect_databases(self) -> dict[str, str]:
        engines: dict[str, str] = {}
        source = _setting_line(self.discovery, DATABASES_SETTING)
        for alias in sorted(settings.DATABASES):
            engine = str(settings.DATABASES[alias].get(ENGINE_KEY, ''))
            engines[alias] = engine
            schemas = sorted(
                {
                    str(node.metadata.get('schema'))
                    for node in self.discovery.builder.nodes()
                    if node.type == NodeType.MODEL and node.metadata.get('schema')
                }
            )
            label = 'PostgreSQL' if engine == POSTGRES_ENGINE else engine.rsplit('.', 1)[-1]
            self.discovery.builder.add_node(
                Node(
                    id=database_id(alias),
                    type=NodeType.DATABASE,
                    layer=Layer.DATA,
                    label=f'{label} ({alias})',
                    group=INFRASTRUCTURE_GROUP,
                    description='Django database connection.',
                    confidence=Confidence.VERIFIED,
                    source=source,
                    metadata={'alias': alias, 'engine': engine, 'schemas': list[JsonValue](schemas)},
                )
            )
        return engines

    def _collect_broker(self) -> str | None:
        broker_url = getattr(settings, BROKER_SETTING, None)
        if not isinstance(broker_url, str) or not broker_url:
            return None
        scheme = urlsplit(broker_url).scheme
        self.discovery.builder.add_node(
            Node(
                id=CELERY_BROKER_ID,
                type=NodeType.QUEUE,
                layer=Layer.INFRASTRUCTURE,
                label=f'Celery broker ({scheme})',
                group=INFRASTRUCTURE_GROUP,
                description='Message broker of the Celery worker and beat.',
                confidence=Confidence.VERIFIED,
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
            metadata['setting'] = KAFKA_SETTING if hasattr(settings, KAFKA_SETTING) else None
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
                    if engine == POSTGRES_ENGINE:
                        builder.add_edge(
                            Edge(
                                source=database_id(alias),
                                target=source,
                                type=EdgeType.CONNECTS_TO,
                                label='engine matches image',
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
        """Event contracts from settings, attributed to the context whose constants declare them."""
        settings_module = sys.modules.get(SETTINGS_MODULE)
        analysis = self.discovery.index.module(SETTINGS_MODULE)
        if settings_module is None or analysis is None:
            return
        source = _setting_line(self.discovery, EVENT_CONTRACTS_SETTING)
        kafka_containers = [
            container_id(service.name)
            for service in services
            if service.image_starts_with(KAFKA_IMAGE_PREFIX)
        ]
        for local_name, qualified in self._event_contract_sources(analysis):
            contracts = getattr(settings_module, local_name, ())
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
        analysis = self.discovery.index.module(CELERY_APP_MODULE)
        if analysis is None:
            return None
        for node in ast.walk(analysis.tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == AUTODISCOVER_CALL
            ):
                return self.discovery.locator.backend_ref(analysis.path, node.lineno, AUTODISCOVER_CALL)
        return None
