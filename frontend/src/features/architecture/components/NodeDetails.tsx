'use client'

import { getMessages } from '@/shared/i18n'

import { layerColor, methodColor } from '../model/appearance'
import { edgeTypeLabel, layerLabel, nodeTypeLabel } from '../model/labels'
import type { GraphEdge, GraphNode } from '../model/types'
import { MetadataView } from './MetadataView'

type NodeDetailsProps = {
  node: GraphNode
  groupLabel: string | null
  outgoing: readonly GraphEdge[]
  incoming: readonly GraphEdge[]
  nodesById: ReadonlyMap<string, GraphNode>
  onSelect: (nodeId: string) => void
  onClose: () => void
}

type RelationListProps = {
  title: string
  edges: readonly GraphEdge[]
  direction: 'source' | 'target'
  nodesById: ReadonlyMap<string, GraphNode>
  onSelect: (nodeId: string) => void
}

function RelationList({ title, edges, direction, nodesById, onSelect }: RelationListProps) {
  const messages = getMessages().docsDiagram
  return (
    <section>
      <h3 className="text-sm font-semibold text-text">{title}</h3>
      {edges.length === 0 ? (
        <p className="text-sm text-text-muted">{messages.noRelations}</p>
      ) : (
        <ul className="mt-1 space-y-1">
          {edges.map((edge) => {
            const otherId = direction === 'target' ? edge.target : edge.source
            const other = nodesById.get(otherId)
            return (
              <li key={edge.id}>
                <button
                  type="button"
                  onClick={() => onSelect(otherId)}
                  className="flex min-h-tap w-full flex-col items-start rounded-md px-2 py-1 text-left hover:bg-surface-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60"
                >
                  <span className="text-xs text-text-muted">
                    {edgeTypeLabel(messages, edge.type)}
                    {edge.confidence === 'verified' ? '' : ` · ${messages.confidenceLevels[edge.confidence]}`}
                    {edge.label ? ` · ${edge.label}` : ''}
                  </span>
                  <span className="text-sm font-semibold text-brand-ink">{other?.label ?? otherId}</span>
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

export function NodeDetails({ node, groupLabel, outgoing, incoming, nodesById, onSelect, onClose }: NodeDetailsProps) {
  const messages = getMessages().docsDiagram
  const source = node.source ? `${node.source.file}${node.source.line ? `:${node.source.line}` : ''}` : null

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs text-text-muted">{nodeTypeLabel(messages, node.type)}</p>
          <h2 className="break-all text-h3 font-semibold text-text">{node.label}</h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="min-h-tap min-w-tap rounded-md border border-border text-text hover:bg-surface-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60"
          aria-label={messages.closeDetails}
        >
          ×
        </button>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-text-muted">{messages.layer}</dt>
        <dd className="flex items-center gap-2 text-text">
          <span aria-hidden="true" className="h-3 w-3 rounded-sm" style={{ backgroundColor: layerColor(node.layer) }} />
          {layerLabel(messages, node.layer)}
        </dd>
        {groupLabel ? (
          <>
            <dt className="text-text-muted">{messages.group}</dt>
            <dd className="text-text">{groupLabel}</dd>
          </>
        ) : null}
        <dt className="text-text-muted">{messages.confidence}</dt>
        <dd className="text-text">
          <span className="font-semibold">{messages.confidenceLevels[node.confidence]}</span>
          <span className="block text-xs text-text-muted">{messages.confidenceHelp[node.confidence]}</span>
        </dd>
        {node.method ? (
          <>
            <dt className="text-text-muted">{messages.method}</dt>
            <dd>
              <span className="rounded-sm px-1.5 text-xs font-semibold text-white" style={{ backgroundColor: methodColor(node.method) }}>
                {node.method}
              </span>
            </dd>
          </>
        ) : null}
        {node.path ? (
          <>
            <dt className="text-text-muted">{messages.path}</dt>
            <dd className="break-all font-mono text-xs text-text">{node.path}</dd>
          </>
        ) : null}
        {source ? (
          <>
            <dt className="text-text-muted">{messages.source}</dt>
            <dd className="break-all font-mono text-xs text-text">{source}</dd>
          </>
        ) : null}
      </dl>
      {node.description ? (
        <section>
          <h3 className="text-sm font-semibold text-text">{messages.description}</h3>
          <p className="text-sm text-text">{node.description}</p>
        </section>
      ) : null}
      <section>
        <h3 className="mb-1 text-sm font-semibold text-text">{messages.metadata}</h3>
        <MetadataView metadata={node.metadata} />
      </section>
      <RelationList title={messages.outgoing} edges={outgoing} direction="target" nodesById={nodesById} onSelect={onSelect} />
      <RelationList title={messages.incoming} edges={incoming} direction="source" nodesById={nodesById} onSelect={onSelect} />
    </div>
  )
}
