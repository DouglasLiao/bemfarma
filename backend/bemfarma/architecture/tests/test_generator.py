import json
from pathlib import Path

import pytest
from fastapi import routing

from bemfarma.architecture.constants import (
    Confidence,
    EdgeType,
    ImplementationStatus,
    NodeType,
)
from bemfarma.architecture.generator import generate_graph, render_graph
from bemfarma.architecture.schema import JsonObject, JsonValue
from bemfarma.architecture.sources import RepositoryLayoutError
from bemfarma.architecture.tests.constants import CATALOG_DETAIL_PATH, CATALOG_LIST_PATH, REFRESH_PATH
from config.app import create_app
from config.cli import main as cli_main
from config.environment import BACKEND_DIR, get_settings


def _graph(repo_root: Path) -> JsonObject:
    return generate_graph(repo_root=repo_root, backend_dir=BACKEND_DIR)


def _items(graph: JsonObject, key: str) -> list[JsonObject]:
    value = graph[key]
    assert isinstance(value, list)
    return [item for item in value if isinstance(item, dict)]


def _nodes(graph: JsonObject) -> dict[str, JsonObject]:
    return {str(node['id']): node for node in _items(graph, 'nodes')}


def _edges(graph: JsonObject) -> dict[str, JsonObject]:
    return {str(edge['id']): edge for edge in _items(graph, 'edges')}


def _metadata(node: JsonObject) -> JsonObject:
    metadata = node['metadata']
    assert isinstance(metadata, dict)
    return metadata


def _registered_paths() -> set[str]:
    return {
        str(context.path_format)
        for context in routing.iter_route_contexts(create_app(get_settings()).routes)
        if isinstance(context.original_route, routing.APIRoute)
    }


def test_graph_has_unique_nodes_and_edges_with_valid_endpoints(repo_root: Path) -> None:
    graph = _graph(repo_root)
    nodes = _items(graph, 'nodes')
    edges = _items(graph, 'edges')
    node_ids = [str(node['id']) for node in nodes]
    edge_ids = [str(edge['id']) for edge in edges]

    assert len(node_ids) == len(set(node_ids))
    assert len(edge_ids) == len(set(edge_ids))
    for edge in edges:
        assert edge['source'] in node_ids
        assert edge['target'] in node_ids
    assert graph['schemaVersion'] == '1.0'


def test_every_endpoint_is_a_registered_route(repo_root: Path) -> None:
    graph = _graph(repo_root)
    registered = _registered_paths()
    endpoints = [node for node in _items(graph, 'nodes') if node['type'] == NodeType.ENDPOINT.value]

    assert {str(node['path']) for node in endpoints} <= registered
    for node in endpoints:
        assert node['confidence'] == Confidence.VERIFIED.value or _metadata(node).get('note')


def test_catalog_endpoints_carry_handler_parameters_and_codes(repo_root: Path) -> None:
    nodes = _nodes(_graph(repo_root))

    listing = _metadata(nodes[f'endpoint:GET {CATALOG_LIST_PATH}'])
    detail = _metadata(nodes[f'endpoint:GET {CATALOG_DETAIL_PATH}'])

    assert listing['public'] is True
    assert listing['successCodes'] == ['success.catalog_products_listed']
    assert 'error.validation_failed' in _strings(listing['errorCodes'])
    assert {'name': 'limit', 'type': 'int'} in _list(listing['queryParameters'])
    assert detail['pathParameters'] == [{'name': 'product_id', 'converter': 'uuid'}]
    assert {'ProductPageSchema', 'ProductSchema'} <= _schema_names(listing['responseSchemas'])
    assert detail['errorCodes'] == ['error.catalog_product_not_found']


def test_codes_of_exceptions_caught_in_a_tuple_are_listed(repo_root: Path) -> None:
    nodes = _nodes(_graph(repo_root))

    refresh = _metadata(nodes[f'endpoint:POST {REFRESH_PATH}'])

    assert {'error.accounts_refresh_token_invalid', 'error.accounts_refresh_token_reused'} <= set(
        _strings(refresh['errorCodes'])
    )


def test_handlers_reach_queries_through_the_injected_service(repo_root: Path) -> None:
    edges = _edges(_graph(repo_root))

    edge = edges['calls:handler:catalog.list_products->query:catalog.list_active_products']

    assert edge['confidence'] == Confidence.INFERRED.value
    assert f'routes_to:endpoint:GET {CATALOG_LIST_PATH}->handler:catalog.list_products' in edges


def test_queries_read_and_commands_write_models(repo_root: Path) -> None:
    edges = _edges(_graph(repo_root))

    read = edges['reads:query:catalog.get_product->model:catalog.Product']
    write = edges['writes:command:inventory.reserve->model:inventory.StockItem']

    assert read['confidence'] == Confidence.VERIFIED.value
    assert write['confidence'] == Confidence.INFERRED.value
    assert 'calls:command:inventory.reserve->policy:inventory.allocate_fefo' in edges
    assert 'calls:command:inventory.reserve->service:messaging.outbox.record_event' in edges
    assert not [
        edge
        for edge in edges.values()
        if edge['type'] == EdgeType.CALLS and str(edge['target']).startswith('model:')
    ]


def test_foreign_keys_are_verified_and_soft_links_inferred(repo_root: Path) -> None:
    edges = _edges(_graph(repo_root))

    foreign_key = edges['relates_to:model:inventory.ReservationAllocation->model:inventory.StockItem']
    soft_link = edges['references:model:inventory.StockItem->module:catalog']

    assert foreign_key['confidence'] == Confidence.VERIFIED.value
    assert soft_link['confidence'] == Confidence.INFERRED.value


def test_contexts_without_code_are_reported_as_scaffolds(repo_root: Path) -> None:
    nodes = _nodes(_graph(repo_root))

    assert _metadata(nodes['module:ordering'])['status'] == ImplementationStatus.SCAFFOLD.value
    assert _metadata(nodes['module:catalog'])['status'] == ImplementationStatus.IMPLEMENTED.value


def test_tasks_schedules_events_and_infrastructure_are_linked(repo_root: Path) -> None:
    graph = _graph(repo_root)
    nodes = _nodes(graph)
    edges = _edges(graph)

    assert 'triggers:schedule:messaging-relay-outbox->task:messaging.relay_outbox' in edges
    assert 'executes:container:worker->task:inventory.expire_reservations' in edges
    assert 'publishes:module:inventory->event:inventory.reservation_created.v1' in edges
    assert _metadata(nodes['container:kafka'])['status'] == ImplementationStatus.IN_USE.value
    assert (
        _metadata(nodes['schedule:messaging-relay-outbox'])['schedule'] == 'MESSAGING_RELAY_INTERVAL_SECONDS'
    )
    assert (
        edges['connects_to:database:default->container:postgres']['confidence'] == Confidence.INFERRED.value
    )


def test_frontend_pages_features_and_fetches_are_discovered(repo_root: Path) -> None:
    graph = _graph(repo_root)
    nodes = _nodes(graph)
    edges = _edges(graph)

    assert 'imports:page:/docs-diagram->module:frontend.architecture' in edges
    assert f'calls:module:frontend.catalog->endpoint:GET {CATALOG_LIST_PATH}' in edges
    assert _metadata(nodes['module:frontend.cart'])['status'] == ImplementationStatus.SCAFFOLD.value


def test_output_is_deterministic_and_has_no_secrets_or_absolute_paths(repo_root: Path) -> None:
    first = render_graph(_graph(repo_root))
    second = render_graph(_graph(repo_root))

    assert first == second
    assert str(repo_root) not in first
    # Quoted like `validate_graph`: `/app` alone also matches the relative `frontend/src/app/`.
    assert f'"{BACKEND_DIR}' not in first
    assert 'do-not-publish-this' not in first
    assert get_settings().jwt_signing_key not in first
    assert get_settings().postgres_password not in first


def test_layout_gives_each_node_a_distinct_cell(repo_root: Path) -> None:
    cells: list[tuple[JsonValue, JsonValue]] = []
    for node in _items(_graph(repo_root), 'nodes'):
        layout = node['layout']
        assert isinstance(layout, dict)
        cells.append((layout['column'], layout['row']))

    assert len(cells) == len(set(cells))


def test_incomplete_repository_root_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(RepositoryLayoutError):
        generate_graph(repo_root=tmp_path, backend_dir=BACKEND_DIR)


def test_check_mode_fails_when_the_committed_graph_is_stale(
    repo_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / 'architecture.json'
    command = ['build-architecture-graph', '--repo-root', str(repo_root), '--output', str(output)]
    assert cli_main(command) == 0
    assert cli_main([*command, '--check']) == 0

    stale = json.loads(output.read_text(encoding='utf-8'))
    stale['nodes'] = []
    output.write_text(json.dumps(stale), encoding='utf-8')

    assert cli_main([*command, '--check']) == 1
    assert 'out of date' in capsys.readouterr().err


def _list(value: JsonValue) -> list[JsonValue]:
    assert isinstance(value, list)
    return value


def _strings(value: JsonValue) -> list[str]:
    return [str(item) for item in _list(value)]


def _schema_names(schemas: JsonValue) -> set[str]:
    return {str(item['name']) for item in _list(schemas) if isinstance(item, dict)}
