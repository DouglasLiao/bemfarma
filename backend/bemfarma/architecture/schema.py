"""Typed, framework-independent model of the architecture graph and its JSON rendering."""

from dataclasses import dataclass, field

from bemfarma.architecture.constants import (
    Confidence,
    EdgeType,
    GroupKind,
    ImplementationStatus,
    Layer,
    NodeType,
)

type JsonValue = str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class SourceRef:
    """Repository-relative location of the code or configuration that proves a finding."""

    file: str
    line: int | None = None
    symbol: str | None = None

    def to_json(self) -> JsonObject:
        return {'file': self.file, 'line': self.line, 'symbol': self.symbol}


@dataclass(frozen=True, slots=True)
class Group:
    id: str
    label: str
    kind: GroupKind
    status: ImplementationStatus
    description: str | None = None

    def to_json(self) -> JsonObject:
        return {
            'id': self.id,
            'label': self.label,
            'kind': self.kind.value,
            'status': self.status.value,
            'description': self.description,
        }


@dataclass(slots=True)
class Node:
    id: str
    type: NodeType
    label: str
    confidence: Confidence
    layer: Layer
    group: str | None = None
    description: str | None = None
    source: SourceRef | None = None
    method: str | None = None
    path: str | None = None
    metadata: JsonObject = field(default_factory=dict)
    column: int = 0
    row: int = 0

    def to_json(self) -> JsonObject:
        return {
            'id': self.id,
            'type': self.type.value,
            'layer': self.layer.value,
            'label': self.label,
            'group': self.group,
            'description': self.description,
            'method': self.method,
            'path': self.path,
            'confidence': self.confidence.value,
            'source': self.source.to_json() if self.source else None,
            'metadata': self.metadata,
            'layout': {'column': self.column, 'row': self.row},
        }


@dataclass(frozen=True, slots=True)
class Edge:
    source: str
    target: str
    type: EdgeType
    confidence: Confidence
    label: str | None = None
    evidence: SourceRef | None = None

    @property
    def id(self) -> str:
        return f'{self.type.value}:{self.source}->{self.target}'

    def to_json(self) -> JsonObject:
        return {
            'id': self.id,
            'source': self.source,
            'target': self.target,
            'type': self.type.value,
            'label': self.label,
            'confidence': self.confidence.value,
            'evidence': self.evidence.to_json() if self.evidence else None,
        }
