"""Accumulates findings without duplicates and renders the ordered, laid-out graph."""

from bemfarma.architecture.constants import (
    FRONTEND_MODULE_COLUMN,
    LAYER_ORDER,
    LAYOUT_COLUMN_BY_NODE_TYPE,
    LAYOUT_COLUMN_UNKNOWN,
    LIMITATIONS,
    PROJECT_NAME,
    SCHEMA_VERSION,
    Confidence,
    EdgeType,
    Layer,
    NodeType,
)
from bemfarma.architecture.schema import Edge, Group, JsonObject, JsonValue, Node

CONFIDENCE_RANK = {Confidence.VERIFIED: 2, Confidence.INFERRED: 1, Confidence.UNKNOWN: 0}


class DuplicateNodeError(ValueError):
    def __init__(self, node_id: str) -> None:
        super().__init__(f'Node {node_id!r} was discovered twice with different types.')


class GraphBuilder:
    def __init__(self) -> None:
        self._groups: dict[str, Group] = {}
        self._nodes: dict[str, Node] = {}
        self._edges: dict[str, Edge] = {}
        self.stack: dict[str, list[str]] = {'languages': [], 'frameworks': []}

    def add_group(self, group: Group) -> None:
        self._groups.setdefault(group.id, group)

    def add_node(self, node: Node) -> Node:
        existing = self._nodes.get(node.id)
        if existing is None:
            self._nodes[node.id] = node
            return node
        if existing.type != node.type:
            raise DuplicateNodeError(node.id)
        return existing

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def node(self, node_id: str) -> Node | None:
        return self._nodes.get(node_id)

    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def add_edge(self, edge: Edge) -> None:
        """Keep one edge per (type, source, target); the strongest confidence wins."""
        existing = self._edges.get(edge.id)
        if existing is None or CONFIDENCE_RANK[edge.confidence] > CONFIDENCE_RANK[existing.confidence]:
            self._edges[edge.id] = edge

    def edges(self) -> list[Edge]:
        return list(self._edges.values())

    def _layout(self) -> None:
        group_order = {group_id: index for index, group_id in enumerate(self._groups)}
        columns: dict[int, list[Node]] = {}
        for node in self._nodes.values():
            if node.type == NodeType.MODULE and node.layer == Layer.FRONTEND:
                column = FRONTEND_MODULE_COLUMN
            else:
                column = LAYOUT_COLUMN_BY_NODE_TYPE.get(node.type, LAYOUT_COLUMN_UNKNOWN)
            columns.setdefault(column, []).append(node)
        for column, members in columns.items():
            members.sort(
                key=lambda item: (
                    item.type == NodeType.MODULE,
                    group_order.get(item.group or '', len(group_order)),
                    item.label,
                    item.id,
                )
            )
            for row, node in enumerate(members):
                node.column = column
                node.row = row

    def _stats(self, nodes: list[Node], edges: list[Edge]) -> JsonObject:
        by_type: dict[str, JsonValue] = {}
        for node_type in NodeType:
            count = sum(1 for node in nodes if node.type == node_type)
            if count:
                by_type[node_type.value] = count
        return {
            'nodes': len(nodes),
            'edges': len(edges),
            'verifiedNodes': sum(1 for node in nodes if node.confidence == Confidence.VERIFIED),
            'inferredNodes': sum(1 for node in nodes if node.confidence == Confidence.INFERRED),
            'unknownNodes': sum(1 for node in nodes if node.confidence == Confidence.UNKNOWN),
            'verifiedEdges': sum(1 for edge in edges if edge.confidence == Confidence.VERIFIED),
            'inferredEdges': sum(1 for edge in edges if edge.confidence == Confidence.INFERRED),
            'endpoints': sum(1 for node in nodes if node.type == NodeType.ENDPOINT),
            'nodesByType': by_type,
        }

    def build(self) -> JsonObject:
        self._layout()
        nodes = sorted(self._nodes.values(), key=lambda node: node.id)
        edges = sorted(self._edges.values(), key=lambda edge: edge.id)
        groups: list[JsonValue] = [group.to_json() for group in self._groups.values()]
        layers: list[JsonValue] = [layer.value for layer in LAYER_ORDER]
        node_types: list[JsonValue] = [node_type.value for node_type in NodeType]
        edge_types: list[JsonValue] = [edge_type.value for edge_type in EdgeType]
        limitations: list[JsonValue] = list(LIMITATIONS)
        languages: list[JsonValue] = list(self.stack['languages'])
        frameworks: list[JsonValue] = list(self.stack['frameworks'])
        return {
            'schemaVersion': SCHEMA_VERSION,
            'project': {'name': PROJECT_NAME, 'languages': languages, 'frameworks': frameworks},
            'layers': layers,
            'nodeTypes': node_types,
            'edgeTypes': edge_types,
            'groups': groups,
            'nodes': [node.to_json() for node in nodes],
            'edges': [edge.to_json() for edge in edges],
            'stats': self._stats(nodes, edges),
            'limitations': limitations,
        }
