import type { ArchitectureGraph, Confidence, GraphEdge, GraphNode } from './types'

/** Values the user switched off. Empty sets show everything. */
export type GraphFilters = {
  hiddenLayers: ReadonlySet<string>
  hiddenMethods: ReadonlySet<string>
  hiddenConfidences: ReadonlySet<Confidence>
  hiddenGroups: ReadonlySet<string>
}

export const EMPTY_FILTERS: GraphFilters = {
  hiddenLayers: new Set(),
  hiddenMethods: new Set(),
  hiddenConfidences: new Set(),
  hiddenGroups: new Set()
}

export const MAX_SEARCH_RESULTS = 8

export function toggle<T>(values: ReadonlySet<T>, value: T): ReadonlySet<T> {
  const next = new Set(values)
  if (next.has(value)) {
    next.delete(value)
  } else {
    next.add(value)
  }
  return next
}

export function isNodeVisible(node: GraphNode, filters: GraphFilters): boolean {
  if (filters.hiddenLayers.has(node.layer) || filters.hiddenConfidences.has(node.confidence)) {
    return false
  }
  if (node.group !== null && filters.hiddenGroups.has(node.group)) {
    return false
  }
  return node.method === null || !filters.hiddenMethods.has(node.method)
}

export function visibleNodeIds(graph: ArchitectureGraph, filters: GraphFilters): ReadonlySet<string> {
  return new Set(graph.nodes.filter((node) => isNodeVisible(node, filters)).map((node) => node.id))
}

export function visibleEdges(
  graph: ArchitectureGraph,
  visible: ReadonlySet<string>,
  filters: GraphFilters
): GraphEdge[] {
  return graph.edges.filter(
    (edge) => visible.has(edge.source) && visible.has(edge.target) && !filters.hiddenConfidences.has(edge.confidence)
  )
}

function searchableText(node: GraphNode): string {
  return [node.label, node.id, node.path, node.description, node.source?.file, node.group]
    .filter((part): part is string => typeof part === 'string')
    .join(' ')
    .toLocaleLowerCase()
}

function labelRank(node: GraphNode, query: string): number {
  const label = node.label.toLocaleLowerCase()
  if (label === query) {
    return 0
  }
  if (label.startsWith(query)) {
    return 1
  }
  return label.includes(query) ? 2 : 3
}

/**
 * Nodes whose label, id, path, description, group, or source file contain every search term,
 * with label matches first.
 */
export function searchNodes(graph: ArchitectureGraph, query: string): GraphNode[] {
  const normalized = query.trim().toLocaleLowerCase()
  const terms = normalized.split(/\s+/).filter(Boolean)
  if (terms.length === 0) {
    return []
  }
  return graph.nodes
    .filter((node) => {
      const haystack = searchableText(node)
      return terms.every((term) => haystack.includes(term))
    })
    .sort((first, second) => labelRank(first, normalized) - labelRank(second, normalized) || first.label.localeCompare(second.label))
}

export type Neighborhood = {
  nodes: ReadonlySet<string>
  edges: ReadonlySet<string>
}

/** The node, its direct neighbors, and the edges between them. */
export function neighborhood(edges: readonly GraphEdge[], nodeId: string): Neighborhood {
  const nodes = new Set([nodeId])
  const connected = new Set<string>()
  for (const edge of edges) {
    if (edge.source === nodeId || edge.target === nodeId) {
      nodes.add(edge.source)
      nodes.add(edge.target)
      connected.add(edge.id)
    }
  }
  return { nodes, edges: connected }
}

export function distinctValues(values: readonly (string | null)[]): string[] {
  return [...new Set(values.filter((value): value is string => value !== null))].sort()
}
