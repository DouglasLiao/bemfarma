"""Bounded contexts, shared kernel, platform apps, public services, use cases, policies, models."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from django.apps import AppConfig, apps
from django.db import models, router
from sqlalchemy import Table
from sqlalchemy.orm import Mapper

from bemfarma.architecture.constants import (
    COMMANDS_FILE,
    CONTEXT_SKIPPED_DIRS,
    DEFAULT_DATABASE_ALIAS,
    KAFKA_CLIENT_PACKAGES,
    MANY_TO_ONE,
    PLATFORM_GROUP,
    PLATFORM_PACKAGE,
    PLATFORM_SKIPPED_MODULES,
    POLICIES_FILE,
    QUERIES_FILE,
    SCHEMA_TABLE_SEPARATOR,
    SERVICES_FILE,
    SHARED_GROUP,
    SHARED_PACKAGE,
    SOFT_LINK_MARKER,
    Confidence,
    EdgeType,
    GroupKind,
    ImplementationStatus,
    Layer,
    NodeType,
    UseCaseKind,
)
from bemfarma.architecture.discovery import (
    MODEL_ID_PREFIX,
    Discovery,
    context_id,
    database_id,
    kernel_id,
    model_id,
    platform_service_id,
    policy_id,
    service_id,
    use_case_id,
)
from bemfarma.architecture.python_ast import FunctionInfo, ModuleAnalysis
from bemfarma.architecture.schema import Edge, Group, JsonObject, JsonValue, Node, SourceRef
from config.model_registry import registry as sqlalchemy_registry

USE_CASE_FILES: tuple[tuple[str, UseCaseKind], ...] = (
    (COMMANDS_FILE, UseCaseKind.COMMAND),
    (QUERIES_FILE, UseCaseKind.QUERY),
)
MODEL_ACCESS_BY_KIND = {
    UseCaseKind.COMMAND: (EdgeType.WRITES, Confidence.INFERRED),
    UseCaseKind.QUERY: (EdgeType.READS, Confidence.VERIFIED),
}


@dataclass(frozen=True)
class Unit:
    """A Django app the graph describes: a bounded context or a platform app."""

    package: str
    label: str
    group: str
    is_context: bool


def _module_name(file_name: str) -> str:
    return file_name.removesuffix('.py').replace('/', '.')


def _python_files(directory: Path) -> list[Path]:
    return sorted(
        path
        for path in directory.rglob('*.py')
        if not CONTEXT_SKIPPED_DIRS.intersection(path.relative_to(directory).parts[:-1])
    )


def _signature(info: FunctionInfo) -> list[JsonValue]:
    arguments = info.node.args
    return [argument.arg for argument in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]]


def _mapped_class_for(table: object) -> type | None:
    for mapper in sqlalchemy_registry.mappers:
        if mapper.local_table is table:
            return mapper.class_
    return None


def _relation(model_field: 'models.Field[object, object]') -> str:
    if model_field.many_to_many:
        return 'many-to-many'
    if model_field.one_to_one:
        return 'one-to-one'
    return MANY_TO_ONE


def _imports_kafka_client(analysis: ModuleAnalysis) -> bool:
    for imported in analysis.imported_modules:
        if imported.split('.', 1)[0] in KAFKA_CLIENT_PACKAGES:
            return True
    return False


class ContextCollector:
    def __init__(self, discovery: Discovery, contexts: Sequence[str], platform_apps: Sequence[str]) -> None:
        self.discovery = discovery
        self.contexts = contexts
        self.units = [
            *(
                Unit(package, package.rsplit('.', 1)[1], package.rsplit('.', 1)[1], True)
                for package in contexts
            ),
            *(Unit(package, package.rsplit('.', 1)[1], PLATFORM_GROUP, False) for package in platform_apps),
        ]
        self._use_case_kinds: dict[str, UseCaseKind] = {}
        self._linked_functions: list[tuple[ModuleAnalysis, FunctionInfo, str]] = []

    def collect(self) -> None:
        self._collect_kernel(SHARED_PACKAGE, SHARED_GROUP, GroupKind.SHARED_KERNEL, Layer.DOMAIN)
        self._collect_kernel(PLATFORM_PACKAGE, PLATFORM_GROUP, GroupKind.PLATFORM, Layer.INFRASTRUCTURE)
        for unit in self.units:
            self._collect_unit(unit)

    def link(self) -> None:
        """Edges between collected nodes; run after every collector registered its symbols."""
        for unit in self.units:
            if unit.is_context:
                self._link_service(unit)
                self._link_imports(unit)
        for analysis, info, source in self._linked_functions:
            self._link_function(analysis, info, source)

    # Shared kernel and platform packages -----------------------------------------------------

    def _collect_kernel(self, package: str, group: str, kind: GroupKind, layer: Layer) -> None:
        locator = self.discovery.locator
        package_dir = locator.backend_dir.joinpath(*package.split('.'))
        self.discovery.builder.add_group(
            Group(id=group, label=package, kind=kind, status=ImplementationStatus.IMPLEMENTED)
        )
        for entry in sorted(package_dir.iterdir()):
            if entry.name.startswith('_') or entry.name in CONTEXT_SKIPPED_DIRS:
                continue
            if entry.is_file() and entry.suffix == '.py':
                module_name, source_path = f'{package}.{entry.stem}', entry
            elif entry.is_dir() and (entry / '__init__.py').is_file():
                module_name, source_path = f'{package}.{entry.name}', entry / '__init__.py'
            else:
                continue
            analysis = self.discovery.index.module(module_name)
            self.discovery.builder.add_node(
                Node(
                    id=kernel_id(module_name),
                    type=NodeType.MODULE,
                    layer=layer,
                    label=module_name.removeprefix('bemfarma.'),
                    group=group,
                    description=analysis.docstring if analysis else None,
                    confidence=Confidence.VERIFIED,
                    source=locator.backend_ref(source_path),
                    metadata={'package': module_name},
                )
            )

    # Units -----------------------------------------------------------------------------------

    def _package_dir(self, package: str) -> Path:
        return self.discovery.locator.backend_dir.joinpath(*package.split('.'))

    @staticmethod
    def _app_config(package: str) -> AppConfig:
        return next(config for config in apps.get_app_configs() if config.name == package)

    def _collect_unit(self, unit: Unit) -> None:
        app_config = self._app_config(unit.package)
        model_count = self._collect_models(app_config.get_models(), unit.group)
        model_count += self._collect_mapped_models(unit.package, unit.label, unit.group)
        if not unit.is_context:
            self._collect_platform_services(unit)
            return
        use_cases = self._collect_use_cases(unit)
        policies = self._collect_policies(unit)
        exported = self._collect_service(unit)
        implemented = bool(use_cases or model_count or exported)
        status = ImplementationStatus.IMPLEMENTED if implemented else ImplementationStatus.SCAFFOLD
        self.discovery.builder.add_group(
            Group(
                id=unit.label,
                label=str(app_config.verbose_name),
                kind=GroupKind.BOUNDED_CONTEXT,
                status=status,
            )
        )
        services = self.discovery.index.module(f'{unit.package}.services')
        self.discovery.builder.add_node(
            Node(
                id=context_id(unit.label),
                type=NodeType.MODULE,
                layer=Layer.DOMAIN,
                label=unit.label,
                group=unit.label,
                description=services.docstring if services else None,
                confidence=Confidence.VERIFIED,
                source=self.discovery.locator.backend_ref(self._package_dir(unit.package) / 'apps.py'),
                metadata={
                    'package': unit.package,
                    'status': status.value,
                    'useCases': use_cases,
                    'policies': policies,
                    'models': model_count,
                    'publicSymbols': exported,
                },
            )
        )

    def _add_function_node(self, analysis: ModuleAnalysis, info: FunctionInfo, node: Node) -> None:
        self.discovery.builder.add_node(node)
        self.discovery.register(f'{analysis.name}.{info.name}', node.id)
        self._linked_functions.append((analysis, info, node.id))

    def _collect_use_cases(self, unit: Unit) -> int:
        count = 0
        for file_name, kind in USE_CASE_FILES:
            analysis = self.discovery.index.module(f'{unit.package}.{_module_name(file_name)}')
            if analysis is None:
                continue
            for info in analysis.public_functions():
                node_id = use_case_id(kind, unit.label, info.name)
                self._use_case_kinds[node_id] = kind
                self._add_function_node(
                    analysis,
                    info,
                    Node(
                        id=node_id,
                        type=NodeType.USE_CASE,
                        layer=Layer.APPLICATION,
                        label=info.name,
                        group=unit.group,
                        description=info.docstring,
                        confidence=Confidence.VERIFIED,
                        source=self.discovery.locator.backend_ref(analysis.path, info.line, info.name),
                        metadata={'kind': kind.value, 'parameters': _signature(info)},
                    ),
                )
                count += 1
        return count

    def _collect_policies(self, unit: Unit) -> int:
        analysis = self.discovery.index.module(f'{unit.package}.{_module_name(POLICIES_FILE)}')
        if analysis is None:
            return 0
        functions = analysis.public_functions()
        for info in functions:
            self._add_function_node(
                analysis,
                info,
                Node(
                    id=policy_id(unit.label, info.name),
                    type=NodeType.POLICY,
                    layer=Layer.DOMAIN,
                    label=info.name,
                    group=unit.group,
                    description=info.docstring,
                    confidence=Confidence.VERIFIED,
                    source=self.discovery.locator.backend_ref(analysis.path, info.line, info.name),
                    metadata={'parameters': _signature(info)},
                ),
            )
        return len(functions)

    def _collect_service(self, unit: Unit) -> list[JsonValue]:
        analysis = self.discovery.index.module(f'{unit.package}.{_module_name(SERVICES_FILE)}')
        exported: list[JsonValue] = list(analysis.exported or ()) if analysis else []
        if analysis is None or not exported:
            return exported
        self.discovery.builder.add_node(
            Node(
                id=service_id(unit.label),
                type=NodeType.SERVICE,
                layer=Layer.APPLICATION,
                label=f'{unit.label}.services',
                group=unit.group,
                description=analysis.docstring,
                confidence=Confidence.VERIFIED,
                source=self.discovery.locator.backend_ref(analysis.path),
                metadata={'exports': exported},
            )
        )
        return exported

    def _collect_platform_services(self, unit: Unit) -> None:
        """Public functions of a platform app, plus the adapter classes that wrap a Kafka client."""
        for path in sorted(self._package_dir(unit.package).glob('*.py')):
            if path.stem.startswith('_') or path.stem in PLATFORM_SKIPPED_MODULES:
                continue
            analysis = self.discovery.index.module(f'{unit.package}.{path.stem}')
            if analysis is None:
                continue
            kafka_client = _imports_kafka_client(analysis)
            for info in analysis.public_functions():
                node_id = platform_service_id(unit.label, path.stem, info.name)
                self._add_function_node(
                    analysis,
                    info,
                    Node(
                        id=node_id,
                        type=NodeType.SERVICE,
                        layer=Layer.INFRASTRUCTURE,
                        label=f'{path.stem}.{info.name}',
                        group=unit.group,
                        description=info.docstring,
                        confidence=Confidence.VERIFIED,
                        source=self.discovery.locator.backend_ref(analysis.path, info.line, info.name),
                        metadata={'module': analysis.name, 'parameters': _signature(info)},
                    ),
                )
                if kafka_client:
                    self.discovery.kafka_clients.add(node_id)
            if kafka_client:
                self._collect_kafka_adapters(unit, path.stem, analysis)

    def _collect_kafka_adapters(self, unit: Unit, module_stem: str, analysis: ModuleAnalysis) -> None:
        for class_info in analysis.classes.values():
            if class_info.name.startswith('_'):
                continue
            node_id = platform_service_id(unit.label, module_stem, class_info.name)
            methods: list[JsonValue] = [
                name for name in sorted(class_info.methods) if not name.startswith('_')
            ]
            self.discovery.builder.add_node(
                Node(
                    id=node_id,
                    type=NodeType.SERVICE,
                    layer=Layer.INFRASTRUCTURE,
                    label=f'{module_stem}.{class_info.name}',
                    group=unit.group,
                    description=class_info.docstring,
                    confidence=Confidence.VERIFIED,
                    source=self.discovery.locator.backend_ref(
                        analysis.path, class_info.line, class_info.name
                    ),
                    metadata={'module': analysis.name, 'methods': methods},
                )
            )
            self.discovery.register(f'{analysis.name}.{class_info.name}', node_id)
            self.discovery.kafka_clients.add(node_id)

    # Models ----------------------------------------------------------------------------------

    def _collect_models(self, unit_models: Iterable[type[models.Model]], group: str) -> int:
        count = 0
        for model in unit_models:
            count += 1
            self._collect_model(model, group)
        return count

    def _collect_model(self, model: type[models.Model], group: str) -> None:
        node_id = model_id(model._meta.app_label, model.__name__)
        analysis = self.discovery.index.module(model.__module__)
        class_info = analysis.classes.get(model.__name__) if analysis else None
        schema, _, table_name = str(model._meta.db_table).rpartition(SCHEMA_TABLE_SEPARATOR)
        fields: list[JsonValue] = []
        soft_links: list[JsonValue] = []
        for model_field in model._meta.get_fields():
            if not isinstance(model_field, models.Field):
                continue
            description: JsonObject = {
                'name': model_field.name,
                'type': model_field.get_internal_type(),
                'primaryKey': bool(model_field.primary_key),
                'nullable': bool(model_field.null),
                'relation': None,
            }
            related = model_field.related_model
            if model_field.is_relation and isinstance(related, type) and issubclass(related, models.Model):
                description['relation'] = _relation(model_field)
                description['target'] = str(related._meta.label)
                self.discovery.builder.add_edge(
                    Edge(
                        source=node_id,
                        target=model_id(related._meta.app_label, related.__name__),
                        type=EdgeType.RELATES_TO,
                        label=f'{model_field.name} ({_relation(model_field)})',
                        confidence=Confidence.VERIFIED,
                    )
                )
            help_text = str(model_field.help_text)
            if SOFT_LINK_MARKER in help_text.lower():
                soft_links.append({'field': model_field.name, 'note': help_text})
                self._add_soft_link_edges(node_id, help_text, model._meta.app_label)
            fields.append(description)
        self.discovery.builder.add_node(
            Node(
                id=node_id,
                type=NodeType.MODEL,
                layer=Layer.DATA,
                label=model.__name__,
                group=group,
                description=class_info.docstring if class_info else None,
                confidence=Confidence.VERIFIED,
                source=(
                    self.discovery.locator.backend_ref(analysis.path, class_info.line, model.__name__)
                    if analysis and class_info
                    else None
                ),
                metadata={
                    'schema': schema or None,
                    'table': table_name,
                    'fields': fields,
                    'softLinks': soft_links,
                },
            )
        )
        self.discovery.register(f'{model.__module__}.{model.__name__}', node_id)
        self.discovery.builder.add_edge(
            Edge(
                source=node_id,
                target=database_id(router.db_for_write(model) or 'default'),
                type=EdgeType.STORED_IN,
                label=schema or table_name,
                confidence=Confidence.VERIFIED,
            )
        )

    def _collect_mapped_models(self, package: str, label: str, group: str) -> int:
        """SQLAlchemy models of a context ported to FastAPI (ADR 0015)."""
        mappers = sorted(
            (
                mapper
                for mapper in sqlalchemy_registry.mappers
                if mapper.class_.__module__.startswith(f'{package}.')
            ),
            key=lambda mapper: mapper.class_.__name__,
        )
        for mapper in mappers:
            self._collect_mapped_model(mapper, label, group)
        return len(mappers)

    def _collect_mapped_model(self, mapper: Mapper[object], label: str, group: str) -> None:
        model = mapper.class_
        node_id = model_id(label, model.__name__)
        analysis = self.discovery.index.module(model.__module__)
        class_info = analysis.classes.get(model.__name__) if analysis else None
        table = mapper.local_table
        schema = table.schema if isinstance(table, Table) else None
        table_name = table.name if isinstance(table, Table) else model.__name__
        fields: list[JsonValue] = []
        soft_links: list[JsonValue] = []
        for column in mapper.columns:
            description: JsonObject = {
                'name': column.key,
                'type': type(column.type).__name__,
                'primaryKey': bool(column.primary_key),
                'nullable': bool(column.nullable),
                'relation': None,
            }
            for foreign_key in column.foreign_keys:
                target = _mapped_class_for(foreign_key.column.table)
                if target is None:
                    continue
                description['relation'] = MANY_TO_ONE
                description['target'] = f'{label}.{target.__name__}'
                self.discovery.builder.add_edge(
                    Edge(
                        source=node_id,
                        target=model_id(label, target.__name__),
                        type=EdgeType.RELATES_TO,
                        label=f'{column.key} ({MANY_TO_ONE})',
                        confidence=Confidence.VERIFIED,
                    )
                )
            note = column.doc or ''
            if SOFT_LINK_MARKER in note.lower():
                soft_links.append({'field': column.key, 'note': note})
                self._add_soft_link_edges(node_id, note, label)
            fields.append(description)
        self.discovery.builder.add_node(
            Node(
                id=node_id,
                type=NodeType.MODEL,
                layer=Layer.DATA,
                label=model.__name__,
                group=group,
                description=class_info.docstring if class_info else None,
                confidence=Confidence.VERIFIED,
                source=(
                    self.discovery.locator.backend_ref(analysis.path, class_info.line, model.__name__)
                    if analysis and class_info
                    else None
                ),
                metadata={
                    'schema': schema,
                    'table': table_name,
                    'fields': fields,
                    'softLinks': soft_links,
                    'orm': 'sqlalchemy',
                },
            )
        )
        self.discovery.register(f'{model.__module__}.{model.__name__}', node_id)
        self.discovery.builder.add_edge(
            Edge(
                source=node_id,
                target=database_id(DEFAULT_DATABASE_ALIAS),
                type=EdgeType.STORED_IN,
                label=schema or table_name,
                confidence=Confidence.VERIFIED,
            )
        )

    def _add_soft_link_edges(self, node_id: str, help_text: str, own_label: str) -> None:
        words = {word.strip('.,()').lower() for word in help_text.split()}
        for context in self.contexts:
            other = context.rsplit('.', 1)[1]
            if other != own_label and other in words:
                self.discovery.builder.add_edge(
                    Edge(
                        source=node_id,
                        target=context_id(other),
                        type=EdgeType.REFERENCES,
                        label='soft link (UUID)',
                        confidence=Confidence.INFERRED,
                    )
                )

    # Edges -----------------------------------------------------------------------------------

    def _link_service(self, unit: Unit) -> None:
        services = self.discovery.index.module(f'{unit.package}.{_module_name(SERVICES_FILE)}')
        if services is None or not self.discovery.builder.has_node(service_id(unit.label)):
            return
        for name in services.exported or ():
            target = self.discovery.node_for_symbol(f'{services.name}.{name}')
            if target:
                self.discovery.builder.add_edge(
                    Edge(
                        source=service_id(unit.label),
                        target=target,
                        type=EdgeType.EXPOSES,
                        confidence=Confidence.VERIFIED,
                    )
                )

    def _link_function(self, analysis: ModuleAnalysis, info: FunctionInfo, source: str) -> None:
        index = self.discovery.index
        evidence = self.discovery.locator.backend_ref(analysis.path, info.line, info.name)
        reached = index.trace_calls(analysis, info, self.discovery.symbols.keys())
        for symbol in sorted(self.discovery.callable_symbols(reached)):
            target = self.discovery.symbols[symbol]
            if target != source:
                confidence = Confidence.VERIFIED if reached[symbol] else Confidence.INFERRED
                self.discovery.builder.add_edge(
                    Edge(
                        source=source,
                        target=target,
                        type=EdgeType.CALLS,
                        confidence=confidence,
                        evidence=evidence,
                    )
                )
        kind = self._use_case_kinds.get(source)
        edge_type, confidence = MODEL_ACCESS_BY_KIND[kind] if kind else (EdgeType.USES, Confidence.VERIFIED)
        _, references = index.effective_function(analysis, info)
        for symbol in sorted(references):
            model = self.discovery.symbols.get(symbol)
            if model and model.startswith(MODEL_ID_PREFIX):
                self.discovery.builder.add_edge(
                    Edge(
                        source=source, target=model, type=edge_type, confidence=confidence, evidence=evidence
                    )
                )

    def _link_imports(self, unit: Unit) -> None:
        locator = self.discovery.locator
        for path in _python_files(self._package_dir(unit.package)):
            analysis = self.discovery.index.module_for_path(path)
            if analysis is None:
                continue
            evidence: SourceRef = locator.backend_ref(path)
            for imported in sorted(analysis.imported_modules):
                found = self._import_target(imported, unit.label)
                if found is None:
                    continue
                target, edge_type = found
                self.discovery.builder.add_edge(
                    Edge(
                        source=context_id(unit.label),
                        target=target,
                        type=edge_type,
                        confidence=Confidence.VERIFIED,
                        evidence=evidence,
                    )
                )

    def _import_target(self, imported: str, own_label: str) -> tuple[str, EdgeType] | None:
        """Kernel and platform imports are `imports`; another context's services are `depends_on`."""
        for package in (SHARED_PACKAGE, PLATFORM_PACKAGE):
            if imported.startswith(f'{package}.'):
                return kernel_id('.'.join(imported.split('.')[:3])), EdgeType.IMPORTS
        for context in self.contexts:
            other = context.rsplit('.', 1)[1]
            if other != own_label and (imported == context or imported.startswith(f'{context}.')):
                return context_id(other), EdgeType.DEPENDS_ON
        return None
