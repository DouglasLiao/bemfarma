import type {
  ArchitectureGraph,
  Confidence,
  GraphEdge,
  GraphGroup,
  GraphNode,
  MetadataRecord,
  MetadataValue,
  SourceRef
} from './types'

/** Supported major version; a newer generator must be matched by a frontend update. */
export const SUPPORTED_SCHEMA_MAJOR = '1'

const CONFIDENCES: readonly Confidence[] = ['verified', 'inferred', 'unknown']

type UnknownRecord = { [key: string]: unknown }

export function isRecord(value: unknown): value is UnknownRecord {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function text(value: unknown): string | null {
  return typeof value === 'string' ? value : null
}

function wholeNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isInteger(value) ? value : null
}

function texts(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
}

function confidence(value: unknown): Confidence | null {
  return CONFIDENCES.find((item) => item === value) ?? null
}

function metadataValue(value: unknown): MetadataValue | undefined {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') {
    return value
  }
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : undefined
  }
  if (Array.isArray(value)) {
    return value.map(metadataValue).filter((item): item is MetadataValue => item !== undefined)
  }
  if (isRecord(value)) {
    return metadataRecord(value)
  }
  return undefined
}

function metadataRecord(value: unknown): MetadataRecord {
  const record: MetadataRecord = {}
  if (!isRecord(value)) {
    return record
  }
  for (const [key, item] of Object.entries(value)) {
    const parsed = metadataValue(item)
    if (parsed !== undefined) {
      record[key] = parsed
    }
  }
  return record
}

function sourceRef(value: unknown): SourceRef | null {
  if (!isRecord(value)) {
    return null
  }
  const file = text(value.file)
  return file ? { file, line: wholeNumber(value.line), symbol: text(value.symbol) } : null
}

function node(value: unknown): GraphNode | null {
  if (!isRecord(value)) {
    return null
  }
  const id = text(value.id)
  const type = text(value.type)
  const layer = text(value.layer)
  const label = text(value.label)
  const level = confidence(value.confidence)
  const layout = isRecord(value.layout) ? value.layout : {}
  const column = wholeNumber(layout.column)
  const row = wholeNumber(layout.row)
  if (!id || !type || !layer || !label || !level || column === null || row === null) {
    return null
  }
  return {
    id,
    type,
    layer,
    label,
    group: text(value.group),
    description: text(value.description),
    method: text(value.method),
    path: text(value.path),
    confidence: level,
    source: sourceRef(value.source),
    metadata: metadataRecord(value.metadata),
    layout: { column, row }
  }
}

function edge(value: unknown): GraphEdge | null {
  if (!isRecord(value)) {
    return null
  }
  const id = text(value.id)
  const source = text(value.source)
  const target = text(value.target)
  const type = text(value.type)
  const level = confidence(value.confidence)
  if (!id || !source || !target || !type || !level) {
    return null
  }
  return { id, source, target, type, label: text(value.label), confidence: level, evidence: sourceRef(value.evidence) }
}

function group(value: unknown): GraphGroup | null {
  if (!isRecord(value)) {
    return null
  }
  const id = text(value.id)
  const label = text(value.label)
  if (!id || !label) {
    return null
  }
  return {
    id,
    label,
    kind: text(value.kind) ?? '',
    status: text(value.status) ?? '',
    description: text(value.description)
  }
}

function list<T>(value: unknown, parse: (item: unknown) => T | null): T[] {
  return Array.isArray(value) ? value.map(parse).filter((item): item is T => item !== null) : []
}

/**
 * Validate untrusted JSON into a graph. Malformed nodes are dropped, and edges whose ends were
 * dropped are dropped too, so the canvas never receives dangling references.
 */
export function parseGraph(value: unknown): ArchitectureGraph | null {
  if (!isRecord(value)) {
    return null
  }
  const schemaVersion = text(value.schemaVersion)
  if (!schemaVersion || schemaVersion.split('.')[0] !== SUPPORTED_SCHEMA_MAJOR) {
    return null
  }
  const project = isRecord(value.project) ? value.project : {}
  const nodes = list(value.nodes, node)
  const nodeIds = new Set(nodes.map((item) => item.id))
  const edges = list(value.edges, edge).filter((item) => nodeIds.has(item.source) && nodeIds.has(item.target))
  return {
    schemaVersion,
    project: {
      name: text(project.name) ?? '',
      languages: texts(project.languages),
      frameworks: texts(project.frameworks)
    },
    layers: texts(value.layers),
    groups: list(value.groups, group),
    nodes,
    edges,
    stats: metadataRecord(value.stats),
    limitations: texts(value.limitations)
  }
}
