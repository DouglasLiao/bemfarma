'use client'

import { useMemo, useState } from 'react'

import { getMessages } from '@/shared/i18n'

import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion'
import {
  EMPTY_FILTERS,
  MAX_SEARCH_RESULTS,
  distinctValues,
  neighborhood,
  searchNodes,
  visibleEdges,
  visibleNodeIds
} from '../model/filters'
import type { GraphFilters } from '../model/filters'
import { toFlowEdges, toFlowNodes } from '../model/flow'
import type { ArchitectureGraph } from '../model/types'
import { ArchitectureCanvas } from './ArchitectureCanvas'
import type { FocusRequest } from './ArchitectureCanvas'
import { ExplorerHeader } from './ExplorerHeader'
import { ExplorerSidebar } from './ExplorerSidebar'
import { NodeDetails } from './NodeDetails'
import { SearchBox } from './SearchBox'

type ExplorerViewProps = {
  graph: ArchitectureGraph
  /** Present while a staff session is held; ends it and revokes its refresh token. */
  onSignOut?: () => void
}

export function ExplorerView({ graph, onSignOut }: ExplorerViewProps) {
  const messages = getMessages().docsDiagram
  const reducedMotion = usePrefersReducedMotion()
  const [filters, setFilters] = useState<GraphFilters>(EMPTY_FILTERS)
  const [query, setQuery] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [focus, setFocus] = useState<FocusRequest>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const nodesById = useMemo(() => new Map(graph.nodes.map((node) => [node.id, node])), [graph])
  const methods = useMemo(() => distinctValues(graph.nodes.map((node) => node.method)), [graph])
  const visible = useMemo(() => visibleNodeIds(graph, filters), [graph, filters])
  const edges = useMemo(() => visibleEdges(graph, visible, filters), [graph, visible, filters])
  const results = useMemo(() => searchNodes(graph, query), [graph, query])

  const selected = selectedId ? nodesById.get(selectedId) ?? null : null
  const focusArea = selected && visible.has(selected.id) ? neighborhood(edges, selected.id) : null
  const options = {
    focus: focusArea,
    matches: new Set(results.filter((node) => visible.has(node.id)).map((node) => node.id)),
    selectedId,
    animate: !reducedMotion
  }
  const flowNodes = toFlowNodes(graph.nodes.filter((node) => visible.has(node.id)), options)
  const flowEdges = toFlowEdges(edges, options, nodesById)

  const select = (nodeId: string | null) => setSelectedId(nodeId)
  const pick = (nodeId: string) => {
    if (!visible.has(nodeId)) {
      setFilters(EMPTY_FILTERS)
    }
    setSelectedId(nodeId)
    setFocus((current) => ({ nodeId, nonce: (current?.nonce ?? 0) + 1 }))
  }
  const reset = () => {
    setFilters(EMPTY_FILTERS)
    setQuery('')
    setSelectedId(null)
    setFocus((current) => ({ nodeId: null, nonce: (current?.nonce ?? 0) + 1 }))
  }

  return (
    <div className="grid h-[100dvh] grid-rows-[auto_1fr] bg-bg">
      <header className="flex flex-wrap items-center gap-3 border-b border-border bg-surface px-4 py-3">
        <ExplorerHeader graph={graph} />
        <div className="flex w-full flex-wrap items-center gap-2 lg:ml-auto lg:w-auto lg:flex-nowrap">
          <SearchBox query={query} results={results.slice(0, MAX_SEARCH_RESULTS)} onQueryChange={setQuery} onPick={pick} />
          <button
            type="button"
            onClick={reset}
            className="min-h-tap rounded-md border border-border px-3 text-sm text-text hover:bg-surface-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60"
          >
            {messages.resetView}
          </button>
          <button
            type="button"
            onClick={() => setSidebarOpen((open) => !open)}
            aria-expanded={sidebarOpen}
            aria-controls="architecture-sidebar"
            className="min-h-tap rounded-md border border-border px-3 text-sm text-text hover:bg-surface-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60 lg:hidden"
          >
            {sidebarOpen ? messages.hideFilters : messages.showFilters}
          </button>
          {onSignOut ? (
            <button
              type="button"
              onClick={onSignOut}
              className="min-h-tap rounded-md border border-border px-3 text-sm text-text hover:bg-surface-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60"
            >
              {messages.signOut}
            </button>
          ) : null}
        </div>
      </header>
      <div className="relative flex min-h-0">
        <ExplorerSidebar
          open={sidebarOpen}
          graph={graph}
          methods={methods}
          filters={filters}
          onFiltersChange={setFilters}
        />
        <main className="relative min-w-0 flex-1" aria-label={messages.title}>
          {flowNodes.length === 0 ? (
            <p role="status" className="p-6 text-center text-text-muted">
              {messages.noVisibleNodes}
            </p>
          ) : (
            <ArchitectureCanvas
              nodes={flowNodes}
              edges={flowEdges}
              focus={focus}
              reducedMotion={reducedMotion}
              onSelect={select}
            />
          )}
        </main>
        {selected ? (
          <aside
            aria-label={messages.details}
            className="absolute inset-x-0 bottom-0 z-10 max-h-[60%] overflow-y-auto border-t border-border bg-surface p-4 shadow-pop md:static md:max-h-none md:w-96 md:border-l md:border-t-0"
          >
            <NodeDetails
              node={selected}
              groupLabel={graph.groups.find((group) => group.id === selected.group)?.label ?? selected.group}
              outgoing={graph.edges.filter((edge) => edge.source === selected.id)}
              incoming={graph.edges.filter((edge) => edge.target === selected.id)}
              nodesById={nodesById}
              onSelect={pick}
              onClose={() => setSelectedId(null)}
            />
          </aside>
        ) : null}
      </div>
    </div>
  )
}
