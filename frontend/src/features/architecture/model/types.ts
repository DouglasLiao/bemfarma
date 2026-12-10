/** Normalized architecture graph (schema 1.0) produced by `make docs-diagram`. */

export type Confidence = 'verified' | 'inferred' | 'unknown'

export type MetadataValue =
  | string
  | number
  | boolean
  | null
  | MetadataValue[]
  | { [key: string]: MetadataValue }

export type MetadataRecord = { [key: string]: MetadataValue }

export type SourceRef = {
  file: string
  line: number | null
  symbol: string | null
}

export type GraphNode = {
  id: string
  type: string
  layer: string
  label: string
  group: string | null
  description: string | null
  method: string | null
  path: string | null
  confidence: Confidence
  source: SourceRef | null
  metadata: MetadataRecord
  layout: { column: number, row: number }
}

export type GraphEdge = {
  id: string
  source: string
  target: string
  type: string
  label: string | null
  confidence: Confidence
  evidence: SourceRef | null
}

export type GraphGroup = {
  id: string
  label: string
  kind: string
  status: string
  description: string | null
}

export type ArchitectureGraph = {
  schemaVersion: string
  project: { name: string, languages: string[], frameworks: string[] }
  layers: string[]
  groups: GraphGroup[]
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats: MetadataRecord
  limitations: string[]
}
