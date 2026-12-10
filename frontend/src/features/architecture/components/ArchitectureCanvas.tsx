'use client'

import '@xyflow/react/dist/style.css'

import { Background, Controls, MiniMap, ReactFlow, useReactFlow } from '@xyflow/react'
import type { Edge, NodeMouseHandler, OnNodesChange } from '@xyflow/react'
import { useEffect, useMemo } from 'react'

import { getMessages } from '@/shared/i18n'

import { layerColor } from '../model/appearance'
import { ARCHITECTURE_NODE_TYPE } from '../model/flow'
import type { ArchitectureFlowNode } from '../model/flow'
import { ArchitectureNode } from './ArchitectureNode'

const NODE_TYPES = { [ARCHITECTURE_NODE_TYPE]: ArchitectureNode }
const FOCUS_DURATION_MS = 400
const FOCUS_MAX_ZOOM = 1.2
const MIN_ZOOM = 0.1

/** Move the viewport to one node, or to the whole graph when `nodeId` is null. */
export type FocusRequest = { nodeId: string | null, nonce: number } | null

type ArchitectureCanvasProps = {
  nodes: ArchitectureFlowNode[]
  edges: Edge[]
  focus: FocusRequest
  reducedMotion: boolean
  onSelect: (nodeId: string | null) => void
}

export function ArchitectureCanvas({ nodes, edges, focus, reducedMotion, onSelect }: ArchitectureCanvasProps) {
  const messages = getMessages().docsDiagram.canvas
  const { fitView } = useReactFlow()
  const ariaLabelConfig = useMemo(
    () => ({
      'controls.ariaLabel': messages.controls,
      'controls.zoomIn.ariaLabel': messages.zoomIn,
      'controls.zoomOut.ariaLabel': messages.zoomOut,
      'controls.fitView.ariaLabel': messages.fitView,
      'controls.interactive.ariaLabel': messages.interactive,
      'minimap.ariaLabel': messages.minimap,
      'node.a11yDescription.default': messages.nodeDescription,
      'edge.a11yDescription.default': messages.edgeDescription
    }),
    [messages]
  )

  useEffect(() => {
    if (!focus) {
      return
    }
    const duration = reducedMotion ? 0 : FOCUS_DURATION_MS
    void fitView(focus.nodeId ? { nodes: [{ id: focus.nodeId }], duration, maxZoom: FOCUS_MAX_ZOOM } : { duration })
  }, [focus, fitView, reducedMotion])

  const handleNodeClick: NodeMouseHandler<ArchitectureFlowNode> = (_event, node) => onSelect(node.id)
  // Keyboard selection (Enter/Space on a focused node) arrives as a select change.
  const handleNodesChange: OnNodesChange<ArchitectureFlowNode> = (changes) => {
    for (const change of changes) {
      if (change.type === 'select' && change.selected) {
        onSelect(change.id)
      }
    }
  }

  return (
    <ReactFlow<ArchitectureFlowNode, Edge>
      nodes={nodes}
      edges={edges}
      nodeTypes={NODE_TYPES}
      onNodeClick={handleNodeClick}
      onNodesChange={handleNodesChange}
      onPaneClick={() => onSelect(null)}
      nodesDraggable={false}
      nodesConnectable={false}
      edgesFocusable={false}
      minZoom={MIN_ZOOM}
      onlyRenderVisibleElements
      fitView
      ariaLabelConfig={ariaLabelConfig}
    >
      <Background gap={24} />
      <Controls showInteractive={false} />
      <MiniMap<ArchitectureFlowNode> className="!hidden md:!block" pannable zoomable nodeColor={(node) => layerColor(node.data.node.layer)} />
    </ReactFlow>
  )
}
