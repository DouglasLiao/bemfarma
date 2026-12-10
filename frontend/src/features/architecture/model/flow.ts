import { MarkerType } from '@xyflow/react'
import type { Edge, Node } from '@xyflow/react'

import { COLUMN_WIDTH, MUTED_OPACITY, ROW_HEIGHT, SELECTED_EDGE_COLOR, layerColor } from './appearance'
import type { Neighborhood } from './filters'
import type { GraphEdge, GraphNode } from './types'

export const ARCHITECTURE_NODE_TYPE = 'architecture'

export type ArchitectureNodeData = {
  node: GraphNode
  dimmed: boolean
  matched: boolean
}

export type ArchitectureFlowNode = Node<ArchitectureNodeData, typeof ARCHITECTURE_NODE_TYPE>

type FlowOptions = {
  focus: Neighborhood | null
  matches: ReadonlySet<string>
  selectedId: string | null
  animate: boolean
}

/** Place visible nodes on the generator's column grid, closing the gaps left by hidden ones. */
export function toFlowNodes(nodes: readonly GraphNode[], options: FlowOptions): ArchitectureFlowNode[] {
  const rows = new Map<number, number>()
  const ordered = [...nodes].sort(
    (first, second) => first.layout.column - second.layout.column || first.layout.row - second.layout.row
  )
  return ordered.map((node) => {
    const row = rows.get(node.layout.column) ?? 0
    rows.set(node.layout.column, row + 1)
    const outsideFocus = options.focus !== null && !options.focus.nodes.has(node.id)
    const outsideSearch = options.matches.size > 0 && !options.matches.has(node.id)
    return {
      id: node.id,
      type: ARCHITECTURE_NODE_TYPE,
      position: { x: node.layout.column * COLUMN_WIDTH, y: row * ROW_HEIGHT },
      data: { node, dimmed: outsideFocus || outsideSearch, matched: options.matches.has(node.id) },
      selected: node.id === options.selectedId,
      draggable: false,
      connectable: false
    }
  })
}

export function toFlowEdges(edges: readonly GraphEdge[], options: FlowOptions, nodes: ReadonlyMap<string, GraphNode>): Edge[] {
  return edges.map((edge) => {
    const highlighted = options.focus?.edges.has(edge.id) ?? false
    const muted = options.focus !== null && !highlighted
    const color = highlighted ? SELECTED_EDGE_COLOR : layerColor(nodes.get(edge.source)?.layer ?? '')
    return {
      id: edge.id,
      source: edge.source,
      target: edge.target,
      label: highlighted ? edge.label ?? edge.type : undefined,
      animated: highlighted && options.animate,
      focusable: false,
      markerEnd: { type: MarkerType.ArrowClosed, color },
      style: {
        stroke: color,
        strokeWidth: highlighted ? 2.5 : 1.25,
        strokeDasharray: edge.confidence === 'verified' ? undefined : '6 4',
        opacity: muted ? MUTED_OPACITY : 1
      }
    }
  })
}
