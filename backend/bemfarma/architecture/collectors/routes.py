"""HTTP routes from Django's URL resolver, linked to their DRF handlers and use cases."""

import ast
from collections.abc import Iterator
from dataclasses import dataclass

from django.conf import settings
from django.urls import URLPattern, URLResolver, get_resolver

from bemfarma.architecture.constants import (
    ADMIN_APP_NAME,
    ANY_METHOD,
    ERROR_CODE_ATTRIBUTE,
    ERROR_RESPONSE_HELPER,
    HTTP_METHODS,
    PATH_PARAMETER_PATTERN,
    PLATFORM_CODES_MODULE,
    PROJECT_GROUP,
    PUBLIC_PERMISSION,
    QUERY_PARAMS_ATTRIBUTE,
    SERIALIZER_SUFFIX,
    SUCCESS_RESPONSE_HELPER,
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

AUTHENTICATED_ERROR_CODES = ('NOT_AUTHENTICATED', 'FORBIDDEN')
VALIDATION_ERROR_CODE = 'VALIDATION_FAILED'
VALIDATION_METHOD = 'is_valid'


@dataclass(frozen=True)
class RouteEntry:
    route: str
    urlconf: str
    declared_pattern: str
    namespace: str | None
    pattern: URLPattern | URLResolver


def _walk(
    patterns: list[URLPattern | URLResolver], prefix: str, urlconf: str, namespace: str | None
) -> Iterator[RouteEntry]:
    for pattern in patterns:
        declared = str(pattern.pattern)
        route = f'{prefix}{declared}'
        if isinstance(pattern, URLResolver) and pattern.app_name != ADMIN_APP_NAME:
            nested_conf = str(getattr(pattern.urlconf_module, '__name__', urlconf))
            nested_namespace = ':'.join(part for part in (namespace, pattern.namespace) if part) or None
            yield from _walk(list(pattern.url_patterns), route, nested_conf, nested_namespace)
        else:
            yield RouteEntry(
                route=f'/{route}',
                urlconf=urlconf,
                declared_pattern=declared,
                namespace=namespace,
                pattern=pattern,
            )


def _declaration_line(analysis: ModuleAnalysis | None, declared_pattern: str) -> int | None:
    """Line of the `path('<pattern>', ...)` call that declares a route."""
    if analysis is None:
        return None
    for node in ast.walk(analysis.tree):
        if isinstance(node, ast.Call) and node.args:
            first = node.args[0]
            if isinstance(first, ast.Constant) and first.value == declared_pattern:
                return node.lineno
            if isinstance(first, ast.JoinedStr) and declared_pattern.endswith(
                ''.join(str(part.value) for part in first.values if isinstance(part, ast.Constant))
            ):
                return node.lineno
    return None


class RouteCollector:
    def __init__(self, discovery: Discovery) -> None:
        self.discovery = discovery

    def collect(self) -> None:
        self.discovery.builder.add_group(
            Group(
                id=PROJECT_GROUP,
                label='config',
                kind=GroupKind.PROJECT,
                status=ImplementationStatus.IMPLEMENTED,
            )
        )
        root = str(settings.ROOT_URLCONF)
        resolver = get_resolver()
        for entry in _walk(list(resolver.url_patterns), '', root, None):
            if isinstance(entry.pattern, URLResolver):
                self._add_admin(entry)
            else:
                self._add_route(entry, entry.pattern)

    def _source(self, entry: RouteEntry) -> SourceRef | None:
        analysis = self.discovery.index.module(entry.urlconf)
        if analysis is None:
            return None
        line = _declaration_line(analysis, entry.declared_pattern)
        return self.discovery.locator.backend_ref(analysis.path, line)

    def _add_admin(self, entry: RouteEntry) -> None:
        self.discovery.builder.add_node(
            Node(
                id=endpoint_id(ANY_METHOD, entry.route),
                type=NodeType.ENDPOINT,
                layer=Layer.API,
                label=f'{ANY_METHOD} {entry.route}',
                group=PROJECT_GROUP,
                description='Django admin site (session login, staff only).',
                method=ANY_METHOD,
                path=entry.route,
                confidence=Confidence.VERIFIED,
                source=self._source(entry),
                metadata={'framework': 'django.contrib.admin', 'authentication': ['staff session']},
            )
        )

    def _add_route(self, entry: RouteEntry, pattern: URLPattern) -> None:
        callback = pattern.callback
        view_class = getattr(callback, 'view_class', None)
        source = self._source(entry)
        route_name = self._route_name(entry, pattern)
        path_parameters: list[JsonValue] = [
            {'name': match['name'], 'converter': match['converter'] or 'str'}
            for match in PATH_PARAMETER_PATTERN.finditer(entry.route)
        ]
        if not isinstance(view_class, type):
            self._add_function_route(entry, callback, source, route_name, path_parameters)
            return
        module_name = view_class.__module__
        group = group_for_module(module_name)
        analysis = self.discovery.index.module(module_name)
        class_info = analysis.classes.get(view_class.__name__) if analysis else None
        permissions: list[JsonValue] = [
            permission.__name__ for permission in getattr(view_class, 'permission_classes', ())
        ]
        public = PUBLIC_PERMISSION in permissions
        methods = [method for method in HTTP_METHODS if hasattr(view_class, method.lower())]
        handler = handler_id(group, view_class.__name__)
        self.discovery.builder.add_node(
            Node(
                id=handler,
                type=NodeType.HANDLER,
                layer=Layer.API,
                label=view_class.__name__,
                group=group,
                description=class_info.docstring if class_info else None,
                confidence=Confidence.VERIFIED,
                source=(
                    self.discovery.locator.backend_ref(analysis.path, class_info.line, view_class.__name__)
                    if analysis and class_info
                    else None
                ),
                metadata={'methods': list[JsonValue](methods), 'permissionClasses': permissions},
            )
        )
        for method in methods:
            method_info = class_info.methods.get(method.lower()) if class_info else None
            details = self._method_details(analysis, method_info, public) if analysis else {}
            node_id = endpoint_id(method, entry.route)
            self.discovery.builder.add_node(
                Node(
                    id=node_id,
                    type=NodeType.ENDPOINT,
                    layer=Layer.API,
                    label=f'{method} {entry.route}',
                    group=group,
                    description=class_info.docstring if class_info else None,
                    method=method,
                    path=entry.route,
                    confidence=Confidence.VERIFIED,
                    source=source,
                    metadata={
                        'routeName': route_name,
                        'handler': f'{view_class.__name__}.{method.lower()}',
                        'permissionClasses': permissions,
                        'public': public,
                        'pathParameters': path_parameters,
                        **details,
                    },
                )
            )
            self.discovery.builder.add_edge(
                Edge(source=node_id, target=handler, type=EdgeType.ROUTES_TO, confidence=Confidence.VERIFIED)
            )
            if analysis and method_info:
                self._link_handler(handler, analysis, method_info)

    @staticmethod
    def _route_name(entry: RouteEntry, pattern: URLPattern) -> str | None:
        if not pattern.name:
            return None
        return f'{entry.namespace}:{pattern.name}' if entry.namespace else pattern.name

    def _add_function_route(
        self,
        entry: RouteEntry,
        callback: object,
        source: SourceRef | None,
        route_name: str | None,
        path_parameters: list[JsonValue],
    ) -> None:
        module_name = str(getattr(callback, '__module__', ''))
        qualified_name = str(getattr(callback, '__qualname__', type(callback).__name__))
        self.discovery.builder.add_node(
            Node(
                id=endpoint_id(ANY_METHOD, entry.route),
                type=NodeType.ENDPOINT,
                layer=Layer.API,
                label=f'{ANY_METHOD} {entry.route}',
                group=group_for_module(module_name),
                description=None,
                method=ANY_METHOD,
                path=entry.route,
                confidence=Confidence.INFERRED,
                source=source,
                metadata={
                    'routeName': route_name,
                    'handler': f'{module_name}.{qualified_name}',
                    'pathParameters': path_parameters,
                    'note': 'Function-based view: accepted HTTP methods are not declared statically.',
                },
            )
        )

    def _link_handler(self, handler: str, analysis: ModuleAnalysis, method_info: FunctionInfo) -> None:
        reached = self.discovery.index.trace_calls(analysis, method_info, self.discovery.symbols.keys())
        evidence = self.discovery.locator.backend_ref(analysis.path, method_info.line, method_info.name)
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

    def _method_details(
        self, analysis: ModuleAnalysis, method_info: FunctionInfo | None, public: bool
    ) -> JsonObject:
        """Response codes and serializers declared in one handler method."""
        if method_info is None:
            return {}
        index = self.discovery.index
        success_codes: set[str] = set()
        error_codes: set[str] = set()
        query_parameters: list[JsonValue] = []
        response_serializers: list[JsonValue] = []
        seen_serializers: set[str] = set()
        for node in ast.walk(method_info.node):
            if isinstance(node, ast.ExceptHandler) and node.type is not None:
                exception = analysis.qualify_expression(node.type)
                code = index.string_constant(f'{exception}.{ERROR_CODE_ATTRIBUTE}') if exception else None
                if code:
                    error_codes.add(code)
            if not isinstance(node, ast.Call):
                continue
            callee = analysis.qualify_expression(node.func) or ''
            if isinstance(node.func, ast.Attribute) and node.func.attr == VALIDATION_METHOD:
                code = index.string_constant(f'{PLATFORM_CODES_MODULE}.{VALIDATION_ERROR_CODE}')
                if code:
                    error_codes.add(code)
            helper = callee.rsplit('.', 1)[-1]
            if helper in (SUCCESS_RESPONSE_HELPER, ERROR_RESPONSE_HELPER) and node.args:
                constant = analysis.qualify_expression(node.args[0])
                code = index.string_constant(constant) if constant else None
                if code:
                    (success_codes if helper == SUCCESS_RESPONSE_HELPER else error_codes).add(code)
            if helper.endswith(SERIALIZER_SUFFIX) and helper not in seen_serializers:
                seen_serializers.add(helper)
                class_info = index.class_info(callee)
                fields: list[JsonValue] = [
                    {'name': name, 'type': field_type}
                    for name, field_type in (class_info.declared_fields if class_info else [])
                ]
                reads_query = reads_query_params(node)
                if reads_query:
                    query_parameters.extend(fields)
                else:
                    response_serializers.append({'name': helper, 'fields': fields})
        if not public:
            for name in AUTHENTICATED_ERROR_CODES:
                code = index.string_constant(f'{PLATFORM_CODES_MODULE}.{name}')
                if code:
                    error_codes.add(code)
        return {
            'queryParameters': query_parameters,
            'responseSerializers': response_serializers,
            'successCodes': list[JsonValue](sorted(success_codes)),
            'errorCodes': list[JsonValue](sorted(error_codes)),
        }


def reads_query_params(call: ast.Call) -> bool:
    """True when a serializer is built from `request.query_params`."""
    for keyword in call.keywords:
        value = keyword.value
        if isinstance(value, ast.Attribute) and value.attr == QUERY_PARAMS_ATTRIBUTE:
            return True
    return False
