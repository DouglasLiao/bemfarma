"""State shared by the collectors and the stable identifier scheme of graph nodes."""

from dataclasses import dataclass, field

from bemfarma.architecture.builder import GraphBuilder
from bemfarma.architecture.constants import MODULES_PACKAGE, PROJECT_GROUP, UseCaseKind
from bemfarma.architecture.python_ast import CodeIndex
from bemfarma.architecture.sources import SourceLocator


@dataclass
class Discovery:
    locator: SourceLocator
    index: CodeIndex
    builder: GraphBuilder = field(default_factory=GraphBuilder)
    # Fully qualified Python symbol -> node id, used to turn resolved calls into edges.
    symbols: dict[str, str] = field(default_factory=dict)
    # Nodes whose module imports a Kafka client library.
    kafka_clients: set[str] = field(default_factory=set)

    def register(self, symbol: str, node_id: str) -> None:
        self.symbols[symbol] = node_id

    def callable_symbols(self, reached: dict[str, bool]) -> list[str]:
        """Reached symbols that are call targets; models are linked as reads/writes/uses instead."""
        return [symbol for symbol in reached if not self.symbols[symbol].startswith(MODEL_ID_PREFIX)]

    def node_for_symbol(self, symbol: str) -> str | None:
        return self.symbols.get(self.index.resolve(symbol))


def context_label(module_name: str) -> str | None:
    """`bemfarma.modules.catalog.api.views` -> `catalog`."""
    prefix = f'{MODULES_PACKAGE}.'
    if not module_name.startswith(prefix):
        return None
    return module_name.removeprefix(prefix).split('.', 1)[0]


def group_for_module(module_name: str) -> str:
    return context_label(module_name) or PROJECT_GROUP


def context_id(label: str) -> str:
    return f'module:{label}'


def kernel_id(module_name: str) -> str:
    """`bemfarma.shared.money` -> `module:shared.money`."""
    return f'module:{module_name.removeprefix("bemfarma.")}'


def frontend_feature_id(name: str) -> str:
    return f'module:frontend.{name}'


def service_id(label: str) -> str:
    return f'service:{label}'


def use_case_id(kind: UseCaseKind, label: str, name: str) -> str:
    return f'{kind.value}:{label}.{name}'


def platform_service_id(app_label: str, module: str, name: str) -> str:
    return f'service:{app_label}.{module}.{name}'


def event_id(event_type: str, version: int) -> str:
    return f'event:{event_type}.v{version}'


def policy_id(label: str, name: str) -> str:
    return f'policy:{label}.{name}'


def model_id(label: str, name: str) -> str:
    return f'{MODEL_ID_PREFIX}{label}.{name}'


def handler_id(group: str, name: str) -> str:
    return f'handler:{group}.{name}'


def endpoint_id(method: str, path: str) -> str:
    return f'endpoint:{method} {path}'


def task_id(name: str) -> str:
    return f'task:{name}'


def schedule_id(name: str) -> str:
    return f'schedule:{name}'


def database_id(alias: str) -> str:
    return f'database:{alias}'


def container_id(service: str) -> str:
    return f'container:{service}'


def page_id(route: str) -> str:
    return f'page:{route}'


CELERY_BROKER_ID = 'queue:celery-broker'
MODEL_ID_PREFIX = 'model:'
