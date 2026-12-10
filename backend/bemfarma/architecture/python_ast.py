"""Static analysis of Python modules with `ast`: imports, definitions, calls, and constants.

Nothing here imports or executes the analyzed module.
"""

import ast
from collections.abc import Collection
from dataclasses import dataclass, field
from pathlib import Path

from bemfarma.architecture.constants import SERIALIZER_FIELD_SUFFIX
from bemfarma.architecture.sources import SourceLocator

MAX_RESOLUTION_DEPTH = 10
MAX_TRACED_FUNCTIONS = 200
PRIVATE_PREFIX = '_'
ALL_EXPORTS = '__all__'


def summary(docstring: str | None) -> str | None:
    """First paragraph of a docstring collapsed to one line."""
    if not docstring:
        return None
    paragraph = docstring.strip().split('\n\n', 1)[0]
    return ' '.join(paragraph.split())


@dataclass
class FunctionInfo:
    name: str
    line: int
    docstring: str | None
    node: ast.FunctionDef | ast.AsyncFunctionDef
    calls: set[str] = field(default_factory=set)
    references: set[str] = field(default_factory=set)
    # Method names called on local objects (`service.get_product()`), resolved through constructors.
    attribute_calls: set[str] = field(default_factory=set)

    @property
    def is_private(self) -> bool:
        return self.name.startswith(PRIVATE_PREFIX)


@dataclass
class ClassInfo:
    name: str
    line: int
    docstring: str | None
    bases: list[str]
    methods: dict[str, FunctionInfo] = field(default_factory=dict)
    constants: dict[str, str] = field(default_factory=dict)
    declared_fields: list[tuple[str, str]] = field(default_factory=list)
    decorators: list[ast.expr] = field(default_factory=list)


@dataclass
class ModuleAnalysis:
    name: str
    path: Path
    tree: ast.Module
    docstring: str | None
    imports: dict[str, str] = field(default_factory=dict)
    imported_modules: set[str] = field(default_factory=set)
    functions: dict[str, FunctionInfo] = field(default_factory=dict)
    classes: dict[str, ClassInfo] = field(default_factory=dict)
    constants: dict[str, str] = field(default_factory=dict)
    exported: tuple[str, ...] | None = None

    def qualify(self, local_name: str) -> str | None:
        if local_name in self.imports:
            return self.imports[local_name]
        if local_name in self.functions or local_name in self.classes or local_name in self.constants:
            return f'{self.name}.{local_name}'
        return None

    def qualify_expression(self, expression: ast.expr) -> str | None:
        """Qualified name of `name` or `alias.attr.attr` expressions, when the root is known."""
        if isinstance(expression, ast.Name):
            return self.qualify(expression.id)
        if isinstance(expression, ast.Attribute):
            parent = self.qualify_expression(expression.value)
            return f'{parent}.{expression.attr}' if parent else None
        return None

    def public_functions(self) -> list[FunctionInfo]:
        return [info for info in self.functions.values() if not info.is_private]


def _string_value(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _assigned_name(statement: ast.stmt) -> tuple[str, ast.expr | None] | None:
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
        target = statement.targets[0]
        if isinstance(target, ast.Name):
            return target.id, statement.value
    if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
        return statement.target.id, statement.value
    return None


class _ModuleParser:
    def __init__(self, analysis: ModuleAnalysis) -> None:
        self.analysis = analysis

    def parse(self) -> ModuleAnalysis:
        package = self.analysis.name.rsplit('.', 1)[0]
        for statement in self.analysis.tree.body:
            self._collect_import(statement, package)
        for statement in self.analysis.tree.body:
            self._collect_definition(statement)
        for info in self.analysis.functions.values():
            self._collect_body(info)
        for class_info in self.analysis.classes.values():
            for method in class_info.methods.values():
                self._collect_body(method)
        return self.analysis

    def _collect_import(self, statement: ast.stmt, package: str) -> None:
        if isinstance(statement, ast.Import):
            for alias in statement.names:
                self.analysis.imported_modules.add(alias.name)
                local = alias.asname or alias.name.split('.', 1)[0]
                self.analysis.imports[local] = alias.name if alias.asname else local
        elif isinstance(statement, ast.ImportFrom):
            module = statement.module or ''
            if statement.level:
                base = package.rsplit('.', statement.level - 1)[0] if statement.level > 1 else package
                module = f'{base}.{module}' if module else base
            self.analysis.imported_modules.add(module)
            for alias in statement.names:
                self.analysis.imports[alias.asname or alias.name] = f'{module}.{alias.name}'

    def _collect_definition(self, statement: ast.stmt) -> None:
        if isinstance(statement, ast.FunctionDef | ast.AsyncFunctionDef):
            self.analysis.functions[statement.name] = FunctionInfo(
                name=statement.name,
                line=statement.lineno,
                docstring=summary(ast.get_docstring(statement)),
                node=statement,
            )
        elif isinstance(statement, ast.ClassDef):
            self.analysis.classes[statement.name] = self._class_info(statement)
        else:
            assigned = _assigned_name(statement)
            if assigned is None:
                return
            name, value = assigned
            if name == ALL_EXPORTS and isinstance(value, ast.List | ast.Tuple):
                exported = [_string_value(item) for item in value.elts]
                self.analysis.exported = tuple(item for item in exported if item is not None)
            elif (text := _string_value(value)) is not None:
                self.analysis.constants[name] = text

    def _class_info(self, statement: ast.ClassDef) -> ClassInfo:
        info = ClassInfo(
            name=statement.name,
            line=statement.lineno,
            docstring=summary(ast.get_docstring(statement)),
            bases=[base for base in (self.analysis.qualify_expression(b) for b in statement.bases) if base],
            decorators=list(statement.decorator_list),
        )
        for member in statement.body:
            if isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef):
                info.methods[member.name] = FunctionInfo(
                    name=member.name,
                    line=member.lineno,
                    docstring=summary(ast.get_docstring(member)),
                    node=member,
                )
                continue
            assigned = _assigned_name(member)
            if assigned is None:
                continue
            name, value = assigned
            if (text := _string_value(value)) is not None:
                info.constants[name] = text
            elif isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute):
                if value.func.attr.endswith(SERIALIZER_FIELD_SUFFIX):
                    info.declared_fields.append((name, value.func.attr))
        return info

    def _collect_body(self, info: FunctionInfo) -> None:
        for node in ast.walk(info.node):
            if isinstance(node, ast.Call):
                target = self.analysis.qualify_expression(node.func)
                if target:
                    info.calls.add(target)
                elif isinstance(node.func, ast.Attribute):
                    info.attribute_calls.add(node.func.attr)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                target = self.analysis.qualify(node.id)
                if target:
                    info.references.add(target)


class CodeIndex:
    """Lazily parsed modules of the backend, with re-export and constant resolution."""

    def __init__(self, locator: SourceLocator) -> None:
        self.locator = locator
        self._cache: dict[str, ModuleAnalysis | None] = {}

    def module(self, module_name: str) -> ModuleAnalysis | None:
        if module_name not in self._cache:
            path = self.locator.module_file(module_name)
            self._cache[module_name] = self._parse(module_name, path) if path else None
        return self._cache[module_name]

    def module_for_path(self, path: Path) -> ModuleAnalysis | None:
        relative = path.resolve().relative_to(self.locator.backend_dir).with_suffix('')
        parts = list(relative.parts)
        if parts and parts[-1] == '__init__':
            parts.pop()
        return self.module('.'.join(parts))

    @staticmethod
    def _parse(module_name: str, path: Path) -> ModuleAnalysis:
        tree = ast.parse(path.read_text(encoding='utf-8'), filename=path.name)
        analysis = ModuleAnalysis(
            name=module_name, path=path, tree=tree, docstring=summary(ast.get_docstring(tree))
        )
        return _ModuleParser(analysis).parse()

    def split(self, qualified: str) -> tuple[ModuleAnalysis, list[str]] | None:
        """Split `pkg.module.Symbol.attr` into the longest analyzable module and the rest."""
        parts = qualified.split('.')
        for index in range(len(parts) - 1, 0, -1):
            analysis = self.module('.'.join(parts[:index]))
            if analysis is not None:
                return analysis, parts[index:]
        return None

    def resolve(self, qualified: str) -> str:
        """Follow re-exports (`services.reserve` -> `commands.reserve`) to the defining module."""
        current = qualified
        for _ in range(MAX_RESOLUTION_DEPTH):
            located = self.split(current)
            if located is None:
                return current
            analysis, rest = located
            head = rest[0]
            if head in analysis.imports:
                current = '.'.join([analysis.imports[head], *rest[1:]])
                continue
            return current
        return current

    def string_constant(self, qualified: str) -> str | None:
        """Value of a module constant or a class attribute (searching analyzed base classes)."""
        located = self.split(self.resolve(qualified))
        if located is None:
            return None
        analysis, rest = located
        if len(rest) == 1:
            return analysis.constants.get(rest[0])
        if len(rest) == 2 and rest[0] in analysis.classes:
            return self._class_constant(analysis, analysis.classes[rest[0]], rest[1], 0)
        return None

    def _class_constant(
        self, analysis: ModuleAnalysis, class_info: ClassInfo, name: str, depth: int
    ) -> str | None:
        if name in class_info.constants:
            return class_info.constants[name]
        if depth >= MAX_RESOLUTION_DEPTH:
            return None
        for base in class_info.bases:
            located = self.split(self.resolve(base))
            if located is None:
                continue
            base_module, rest = located
            if len(rest) == 1 and rest[0] in base_module.classes:
                value = self._class_constant(base_module, base_module.classes[rest[0]], name, depth + 1)
                if value is not None:
                    return value
        return None

    def class_info(self, qualified: str) -> ClassInfo | None:
        located = self.split(self.resolve(qualified))
        if located is None:
            return None
        analysis, rest = located
        if len(rest) == 1:
            return analysis.classes.get(rest[0])
        return None

    def effective_function(self, analysis: ModuleAnalysis, info: FunctionInfo) -> tuple[set[str], set[str]]:
        """Calls and references of a function, including those of the private helpers it calls."""
        calls: set[str] = set()
        references: set[str] = set()
        pending = [info]
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current.name in visited:
                continue
            visited.add(current.name)
            calls |= {self.resolve(target) for target in current.calls}
            references |= {self.resolve(target) for target in current.references}
            for target in current.calls | current.references:
                prefix = f'{analysis.name}.'
                local = target.removeprefix(prefix) if target.startswith(prefix) else None
                helper = analysis.functions.get(local) if local else None
                if helper is not None and helper.is_private:
                    pending.append(helper)
        return calls, references

    def trace_calls(
        self, analysis: ModuleAnalysis, info: FunctionInfo, terminals: Collection[str]
    ) -> dict[str, bool]:
        """Terminal symbols reached from a function, mapped to True when reached by direct calls.

        Calls into other analyzed functions are followed until a terminal symbol (a graph node) is
        reached. When a followed function constructs a class (a dependency provider returning an
        implementation), only the methods the caller invokes on local objects are followed, and
        targets reached that way are reported as indirect (False).
        """
        results: dict[str, bool] = {}
        pending: list[tuple[ModuleAnalysis, FunctionInfo, bool, frozenset[str]]] = [
            (analysis, info, True, frozenset(info.attribute_calls))
        ]
        visited: set[tuple[str, int]] = set()
        while pending and len(visited) < MAX_TRACED_FUNCTIONS:
            module, function, direct, attributes = pending.pop()
            key = (module.name, function.line)
            if key in visited:
                continue
            visited.add(key)
            for raw_target in sorted(function.calls):
                target = self.resolve(raw_target)
                if target in terminals:
                    results[target] = results.get(target, False) or direct
                    continue
                located = self.split(target)
                if located is None or len(located[1]) != 1:
                    continue
                target_module, (name,) = located
                if name in target_module.functions:
                    followed = target_module.functions[name]
                    pending.append(
                        (target_module, followed, direct, attributes | frozenset(followed.attribute_calls))
                    )
                elif name in target_module.classes:
                    methods = target_module.classes[name].methods
                    for method_name in sorted(attributes & methods.keys()):
                        method = methods[method_name]
                        pending.append((target_module, method, False, frozenset(method.attribute_calls)))
        return results
