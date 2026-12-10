'use client'

import { useId, useState } from 'react'

import { getMessages } from '@/shared/i18n'

import type { GraphNode } from '../model/types'
import { nodeTypeLabel } from '../model/labels'

type SearchBoxProps = {
  query: string
  results: readonly GraphNode[]
  onQueryChange: (query: string) => void
  onPick: (nodeId: string) => void
}

export function SearchBox({ query, results, onQueryChange, onPick }: SearchBoxProps) {
  const messages = getMessages().docsDiagram
  const inputId = useId()
  const resultsId = useId()
  const [open, setOpen] = useState(false)
  const showResults = open && query.trim() !== ''

  return (
    <div className="relative w-full sm:w-80">
      <label htmlFor={inputId} className="sr-only">
        {messages.searchLabel}
      </label>
      <input
        id={inputId}
        type="search"
        value={query}
        onChange={(event) => {
          onQueryChange(event.target.value)
          setOpen(true)
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            setOpen(false)
          }
        }}
        placeholder={messages.searchPlaceholder}
        aria-controls={resultsId}
        autoComplete="off"
        className="min-h-tap w-full rounded-md border border-border bg-surface px-3 text-text placeholder:text-text-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60"
      />
      {showResults ? (
        <ul
          id={resultsId}
          aria-label={messages.searchResults}
          className="absolute z-20 mt-1 max-h-80 w-full overflow-auto rounded-md border border-border bg-surface shadow-pop"
        >
          {results.length === 0 ? (
            <li className="px-3 py-2 text-sm text-text-muted">{messages.noResults}</li>
          ) : (
            results.map((node) => (
              <li key={node.id}>
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false)
                    onPick(node.id)
                  }}
                  className="flex min-h-tap w-full flex-col items-start px-3 py-1 text-left hover:bg-surface-2 focus:outline-none focus-visible:bg-surface-2"
                >
                  <span className="text-sm font-semibold text-text">{node.label}</span>
                  <span className="text-xs text-text-muted">
                    {nodeTypeLabel(messages, node.type)}
                    {node.group ? ` · ${node.group}` : ''}
                  </span>
                </button>
              </li>
            ))
          )}
        </ul>
      ) : null}
    </div>
  )
}
