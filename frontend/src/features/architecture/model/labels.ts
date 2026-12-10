import type { Messages } from '@/shared/i18n'

type DiagramMessages = Messages['docsDiagram']

/** Translated name of a graph vocabulary value, falling back to the raw value for new ones. */
export function vocabularyLabel(catalog: Readonly<Record<string, string>>, value: string): string {
  return catalog[value] ?? value
}

export function layerLabel(messages: DiagramMessages, layer: string): string {
  return vocabularyLabel(messages.layers, layer)
}

export function nodeTypeLabel(messages: DiagramMessages, type: string): string {
  return vocabularyLabel(messages.nodeTypes, type)
}

export function edgeTypeLabel(messages: DiagramMessages, type: string): string {
  return vocabularyLabel(messages.edgeTypes, type)
}

export function statusLabel(messages: DiagramMessages, status: string): string {
  return vocabularyLabel(messages.statuses, status)
}
