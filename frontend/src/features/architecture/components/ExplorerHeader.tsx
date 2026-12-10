import { defaultLocale, getMessages } from '@/shared/i18n'

import type { ArchitectureGraph } from '../model/types'

const STAT_KEYS = ['nodes', 'edges', 'endpoints', 'inferredEdges'] as const

type ExplorerHeaderProps = {
  graph: ArchitectureGraph
}

export function ExplorerHeader({ graph }: ExplorerHeaderProps) {
  const messages = getMessages().docsDiagram
  const format = new Intl.NumberFormat(defaultLocale)

  return (
    <div className="min-w-0">
      <h1 className="text-h2 font-bold text-brand-ink">
        {messages.title} · {graph.project.name}
      </h1>
      <p className="text-sm text-text-muted">{messages.subtitle}</p>
      <p className="mt-1 text-xs text-text-muted">
        <span className="sr-only">{messages.stack}: </span>
        {[...graph.project.languages, ...graph.project.frameworks].join(' · ')} · {messages.schemaVersion}{' '}
        {graph.schemaVersion}
      </p>
      <ul className="mt-1 flex flex-wrap gap-x-3 text-xs text-text">
        {STAT_KEYS.map((key) => {
          const value = graph.stats[key]
          return typeof value === 'number' ? (
            <li key={key}>
              <strong>{format.format(value)}</strong> {messages.stats[key]}
            </li>
          ) : null
        })}
      </ul>
    </div>
  )
}
