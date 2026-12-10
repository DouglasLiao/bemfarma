'use client'

import { Handle, Position } from '@xyflow/react'
import type { NodeProps } from '@xyflow/react'
import { memo } from 'react'

import { getMessages } from '@/shared/i18n'

import { NODE_WIDTH, layerColor, methodColor } from '../model/appearance'
import type { ArchitectureFlowNode } from '../model/flow'
import { nodeTypeLabel, statusLabel } from '../model/labels'

const DIMMED_OPACITY = 0.35

function ArchitectureNodeView({ data, selected }: NodeProps<ArchitectureFlowNode>) {
  const messages = getMessages().docsDiagram
  const { node } = data
  const status = typeof node.metadata.status === 'string' ? node.metadata.status : null
  const borderStyle = node.confidence === 'verified' ? 'border-solid' : 'border-dashed'
  const highlight = selected ? 'ring-2 ring-magenta-60' : data.matched ? 'ring-2 ring-amber-400' : ''

  return (
    <div
      className={`rounded-md border ${borderStyle} border-border bg-surface px-3 py-2 shadow-card transition-opacity motion-reduce:transition-none ${highlight}`}
      style={{ width: NODE_WIDTH, borderLeft: `6px solid ${layerColor(node.layer)}`, opacity: data.dimmed ? DIMMED_OPACITY : 1 }}
    >
      <Handle type="target" position={Position.Left} isConnectable={false} className="!opacity-0" />
      <div className="flex items-center gap-2 text-xs text-text-muted">
        <span>{nodeTypeLabel(messages, node.type)}</span>
        {node.method ? (
          <span className="rounded-sm px-1.5 font-semibold text-white" style={{ backgroundColor: methodColor(node.method) }}>
            {node.method}
          </span>
        ) : null}
        {node.confidence === 'verified' ? null : (
          <span className="ml-auto italic">{messages.confidenceLevels[node.confidence]}</span>
        )}
      </div>
      <div className="truncate text-sm font-semibold text-text" title={node.label}>
        {node.label}
      </div>
      {status ? <div className="truncate text-xs text-text-muted">{statusLabel(messages, status)}</div> : null}
      <Handle type="source" position={Position.Right} isConnectable={false} className="!opacity-0" />
    </div>
  )
}

export const ArchitectureNode = memo(ArchitectureNodeView)
