'use client'

import { getMessages } from '@/shared/i18n'

import { toggle } from '../model/filters'
import type { GraphFilters } from '../model/filters'
import type { ArchitectureGraph, Confidence } from '../model/types'
import { FilterPanel } from './FilterPanel'
import { Legend } from './Legend'

type ExplorerSidebarProps = {
  open: boolean
  graph: ArchitectureGraph
  methods: readonly string[]
  filters: GraphFilters
  onFiltersChange: (change: (current: GraphFilters) => GraphFilters) => void
}

/** Filters, legend, and known limitations; a drawer on small screens, a column on large ones. */
export function ExplorerSidebar({ open, graph, methods, filters, onFiltersChange }: ExplorerSidebarProps) {
  const messages = getMessages().docsDiagram

  return (
    <aside
      id="architecture-sidebar"
      aria-label={messages.filters}
      className={`${open ? 'block' : 'hidden'} absolute inset-y-0 left-0 z-10 w-72 overflow-y-auto border-r border-border bg-surface p-4 lg:static lg:block`}
    >
      <FilterPanel
        layers={graph.layers}
        methods={methods}
        groups={graph.groups}
        filters={filters}
        onToggleLayer={(layer) =>
          onFiltersChange((current) => ({ ...current, hiddenLayers: toggle(current.hiddenLayers, layer) }))
        }
        onToggleMethod={(method) =>
          onFiltersChange((current) => ({ ...current, hiddenMethods: toggle(current.hiddenMethods, method) }))
        }
        onToggleConfidence={(level: Confidence) =>
          onFiltersChange((current) => ({ ...current, hiddenConfidences: toggle(current.hiddenConfidences, level) }))
        }
        onToggleGroup={(group) =>
          onFiltersChange((current) => ({ ...current, hiddenGroups: toggle(current.hiddenGroups, group) }))
        }
      />
      <div className="mt-6">
        <Legend layers={graph.layers} />
      </div>
      {graph.limitations.length > 0 ? (
        <details className="mt-6 text-xs text-text-muted">
          <summary className="cursor-pointer text-sm font-semibold text-text">{messages.limitations}</summary>
          <ul className="mt-2 list-disc space-y-1 pl-4">
            {graph.limitations.map((limitation) => (
              <li key={limitation}>{limitation}</li>
            ))}
          </ul>
        </details>
      ) : null}
    </aside>
  )
}
