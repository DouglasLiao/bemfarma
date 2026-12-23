"""HTTP routes of the FastAPI application, linked to their handlers, dependencies, and use cases."""

import ast
import importlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from types import FunctionType

from fastapi import FastAPI, routing
from fastapi.dependencies.models import Dependant
from pydantic import BaseModel

from bemfarma.architecture.constants import (
    ACCESS_TOKEN_DEPENDENCY,
    APPLICATION_PACKAGES,
    ERROR_CODE_ATTRIBUTE,
    ERROR_PREFIX,
    PATH_PARAMETER_PATTERN,
    PLATFORM_CODES_MODULE,
    PROJECT_GROUP,
    RATE_LIMIT_DEPENDENCY,
    SCHEMA_SUFFIX,
    SUCCESS_PREFIX,
    VALIDATION_ERROR_CODE,
    Confidence,
    EdgeType,
    GroupKind,
    ImplementationStatus,
    Layer,
    NodeType,
)
from bemfarma.architecture.discovery import Discovery, endpoint_id, group_for_module, handler_id
from bemfarma.architecture.python_ast import FunctionInfo, ModuleAnalysis
from bemfarma.architecture.schema import Edge, Group, JsonObject, JsonValue, Node, SourceRef

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
Callee = FunctionType


@dataclass(frozen=True)
class RouteEntry:
    """One HTTP route as the application serves it, with every dependency it resolves."""

    path: str
    methods: tuple[str, ...]
    name: str | None
    endpoint: Callee
    dependencies: tuple[Callee, ...]
    query_parameters: tuple[tuple[str, str], ...]
    body_model: type[BaseModel] | None


@dataclass
class RouteCodes:
    success: set[str] = field(default_factory=set)
    error: set[str] = field(default_factory=set)


def qualified_name(function: Callee) -> str:
    return f'{function.__module__}.{function.__qualname__}'


def type_label(annotation: object) -> str:
    if isinstance(annotation, type):
        return annotation.__name__
    return str(annotation).replace('typing.', '')


def model_fields(model: type[BaseModel]) -> list[JsonValue]:
    return [{'name': name, 'type': type_label(info.annotation)} for name, info in model.model_fields.items()]


def _walk_dependencies(dependant: Dependant) -> Iterator[Dependant]:
    for dependency in dependant.dependencies:
        yield dependency
        yield from _walk_dependencies(dependency)


def _application_callable(call: object) -> Callee | None:
    if isinstance(call, FunctionType) and call.__module__.startswith(APPLICATION_PACKAGES):
        return call
    return None


def application_routes(app: FastAPI) -> list[RouteEntry]:
    """API routes in registration order; documentation routes and mounts are not part of the graph."""
    entries: list[RouteEntry] = []
    for context in routing.iter_route_contexts(app.routes):
        endpoint = context.endpoint
        if not isinstance(context.original_route, routing.APIRoute) or not isinstance(endpoint, FunctionType):
            continue
        dependant = context.dependant
        if not isinstance(dependant, Dependant):
            continue
        dependencies: list[Callee] = []
        query_parameters: list[tuple[str, str]] = []
        for dependency in [dependant, *_walk_dependencies(dependant)]:
            query_parameters.extend(
                (parameter.name, type_label(parameter.field_info.annotation))
                for parameter in dependency.query_params
            )
            call = _application_callable(dependency.call) if dependency is not dependant else None
            if call is not None and call not in dependencies:
                dependencies.append(call)
        body = context.body_field
        body_annotation = body.field_info.annotation if body is not None else None
        body_model = (
            body_annotation
            if isinstance(body_annotation, type) and issubclass(body_annotation, BaseModel)
            else None
        )
        entries.append(
            RouteEntry(
                path=str(context.path_format),
                methods=tuple(sorted(context.methods or ())),
                name=context.name,
                endpoint=endpoint,
                dependencies=tuple(dependencies),
                query_parameters=tuple(dict.fromkeys(query_parameters)),
                body_model=body_model,
            )
        )
    return entries


def _function_node(analysis: ModuleAnalysis, function: Callee) -> FunctionNode | None:
    """The definition of `function` in its module's tree, including nested ones (closures)."""
    first_line = function.__code__.co_firstlineno
    for node in ast.walk(analysis.tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) or node.name != function.__name__:
            continue
        lines = {node.lineno, *(decorator.lineno for decorator in node.decorator_list)}
        if first_line in lines:
            return node
    return None


class RouteCollector:
    def __init__(self, discovery: Discovery, app: FastAPI) -> None:
        self.discovery = discovery
        self.app = app

    def collect(self) -> None:
        self.discovery.builder.add_group(
            Group(
                id=PROJECT_GROUP,
                label='config',
                kind=GroupKind.PROJECT,
                status=ImplementationStatus.IMPLEMENTED,
            )
        )
        for entry in application_routes(self.app):
            self._add_route(entry)

    def _analysis(self, function: Callee) -> ModuleAnalysis | None:
        return self.discovery.index.module(function.__module__)

    def _add_route(self, entry: RouteEntry) -> None:
        endpoint = entry.endpoint
        analysis = self._analysis(endpoint)
        info = analysis.functions.get(endpoint.__name__) if analysis else None
        group = group_for_module(endpoint.__module__)
        handler = handler_id(group, endpoint.__name__)
        dependency_names = [qualified_name(dependency) for dependency in entry.dependencies]
        public = ACCESS_TOKEN_DEPENDENCY not in dependency_names
        handler_source = (
            self.discovery.locator.backend_ref(analysis.path, info.line, info.name)
            if analysis and info
            else None
        )
        self.discovery.builder.add_node(
            Node(
                id=handler,
                type=NodeType.HANDLER,
                layer=Layer.API,
                label=endpoint.__name__,
                group=group,
                description=info.docstring if info else None,
                confidence=Confidence.VERIFIED,
                source=handler_source,
                metadata={
                    'methods': list[JsonValue](entry.methods),
                    'dependencies': list[JsonValue](sorted(set(dependency_names))),
                },
            )
        )
        codes = self._route_codes(entry)
        details: JsonObject = {
            'routeName': entry.name,
            'handler': f'{endpoint.__module__}.{endpoint.__qualname__}',
            'public': public,
            'authentication': [] if public else ['bearer'],
            'rateLimited': RATE_LIMIT_DEPENDENCY in dependency_names,
            'pathParameters': [
                {'name': match['name'], 'converter': match['converter'] or 'str'}
                for match in PATH_PARAMETER_PATTERN.finditer(self._declared_path(entry))
            ],
            'queryParameters': [{'name': name, 'type': kind} for name, kind in entry.query_parameters],
            'requestSchema': (
                {'name': entry.body_model.__name__, 'fields': model_fields(entry.body_model)}
                if entry.body_model
                else None
            ),
            'responseSchemas': self._response_schemas(entry, analysis, info),
            'successCodes': list[JsonValue](sorted(codes.success)),
            'errorCodes': list[JsonValue](sorted(codes.error)),
        }
        for method in entry.methods:
            node_id = endpoint_id(method, entry.path)
            self.discovery.builder.add_node(
                Node(
                    id=node_id,
                    type=NodeType.ENDPOINT,
                    layer=Layer.API,
                    label=f'{method} {entry.path}',
                    group=group,
                    description=info.docstring if info else None,
                    method=method,
                    path=entry.path,
                    confidence=Confidence.VERIFIED,
                    source=self._declaration(analysis, info),
                    metadata=details,
                )
            )
            self.discovery.builder.add_edge(
                Edge(source=node_id, target=handler, type=EdgeType.ROUTES_TO, confidence=Confidence.VERIFIED)
            )
        if analysis and info:
            self._link_handler(handler, analysis, info, entry)

    def _declared_path(self, entry: RouteEntry) -> str:
        """The path with its converters (`{product_id:uuid}`), as the route declares it."""
        for context in routing.iter_route_contexts(self.app.routes):
            if context.endpoint is entry.endpoint and context.path:
                return str(context.path)
        return entry.path

    def _declaration(self, analysis: ModuleAnalysis | None, info: FunctionInfo | None) -> SourceRef | None:
        """The route decorator (`@router.get(...)`) that registers the handler."""
        if analysis is None or info is None:
            return None
        decorators = info.node.decorator_list
        line = decorators[0].lineno if decorators else info.line
        return self.discovery.locator.backend_ref(analysis.path, line)

    # Response codes ----------------------------------------------------------------------------

    def _route_codes(self, entry: RouteEntry) -> RouteCodes:
        codes = RouteCodes()
        for function in (entry.endpoint, *entry.dependencies):
            analysis = self._analysis(function)
            node = _function_node(analysis, function) if analysis else None
            if analysis and node:
                self._collect_codes(analysis, node, codes, set())
        if entry.query_parameters or entry.body_model is not None:
            validation = self.discovery.index.string_constant(
                f'{PLATFORM_CODES_MODULE}.{VALIDATION_ERROR_CODE}'
            )
            if validation:
                codes.error.add(validation)
        return codes

    def _collect_codes(
        self, analysis: ModuleAnalysis, node: FunctionNode, codes: RouteCodes, visited: set[str]
    ) -> None:
        """Codes a function names: constants it references and `code` of the exceptions it catches.

        Helpers of the same module that it calls (such as `rejected_token()`) are followed.
        """
        if node.name in visited:
            return
        visited.add(node.name)
        index = self.discovery.index
        for child in ast.walk(node):
            if isinstance(child, ast.ExceptHandler) and child.type is not None:
                caught = child.type.elts if isinstance(child.type, ast.Tuple) else [child.type]
                for expression in caught:
                    exception = analysis.qualify_expression(expression)
                    self._add_code(
                        codes,
                        index.string_constant(f'{exception}.{ERROR_CODE_ATTRIBUTE}') if exception else None,
                    )
            elif isinstance(child, ast.Name | ast.Attribute) and isinstance(child.ctx, ast.Load):
                qualified = analysis.qualify_expression(child)
                self._add_code(codes, index.string_constant(qualified) if qualified else None)
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                helper = analysis.functions.get(child.func.id)
                if helper is not None:
                    self._collect_codes(analysis, helper.node, codes, visited)

    @staticmethod
    def _add_code(codes: RouteCodes, code: str | None) -> None:
        if code is None:
            return
        if code.startswith(SUCCESS_PREFIX):
            codes.success.add(code)
        elif code.startswith(ERROR_PREFIX):
            codes.error.add(code)

    # Schemas -----------------------------------------------------------------------------------

    def _response_schemas(
        self, entry: RouteEntry, analysis: ModuleAnalysis | None, info: FunctionInfo | None
    ) -> list[JsonValue]:
        """Pydantic models the handler builds for its response (`ProductSchema.model_validate(...)`)."""
        if analysis is None or info is None:
            return []
        schemas: list[JsonValue] = []
        seen: set[str] = set()
        for child in ast.walk(info.node):
            if not isinstance(child, ast.Name) or not child.id.endswith(SCHEMA_SUFFIX) or child.id in seen:
                continue
            seen.add(child.id)
            model = self._model_class(analysis.qualify(child.id))
            if model is not None and model is not entry.body_model:
                schemas.append({'name': model.__name__, 'fields': model_fields(model)})
        return schemas

    @staticmethod
    def _model_class(qualified: str | None) -> type[BaseModel] | None:
        if not qualified or '.' not in qualified:
            return None
        module_name, _, name = qualified.rpartition('.')
        candidate: object = getattr(importlib.import_module(module_name), name, None)
        if isinstance(candidate, type) and issubclass(candidate, BaseModel):
            return candidate
        return None

    # Calls -------------------------------------------------------------------------------------

    def _link_handler(
        self, handler: str, analysis: ModuleAnalysis, info: FunctionInfo, entry: RouteEntry
    ) -> None:
        """Use cases the handler reaches, directly or through the services its dependencies provide."""
        index = self.discovery.index
        terminals = self.discovery.symbols.keys()
        reached = index.trace_calls(analysis, info, terminals)
        for dependency in entry.dependencies:
            dependency_analysis = self._analysis(dependency)
            dependency_info = (
                dependency_analysis.functions.get(dependency.__name__) if dependency_analysis else None
            )
            if dependency_analysis is None or dependency_info is None:
                continue
            provided = index.trace_calls(
                dependency_analysis,
                dependency_info,
                terminals,
                attribute_calls=info.attribute_calls,
                direct=False,
            )
            for symbol, direct in provided.items():
                reached[symbol] = reached.get(symbol, False) or direct
        evidence = self.discovery.locator.backend_ref(analysis.path, info.line, info.name)
        for symbol in sorted(self.discovery.callable_symbols(reached)):
            confidence = Confidence.VERIFIED if reached[symbol] else Confidence.INFERRED
            self.discovery.builder.add_edge(
                Edge(
                    source=handler,
                    target=self.discovery.symbols[symbol],
                    type=EdgeType.CALLS,
                    confidence=confidence,
                    evidence=evidence,
                )
            )
