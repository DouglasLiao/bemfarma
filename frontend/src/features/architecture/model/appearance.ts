/**
 * Visual conventions of the explorer. Colors identify layers and HTTP methods only; they are not
 * status or security indicators, and every color is paired with a text label.
 */

export const LAYER_COLORS: Readonly<Record<string, string>> = {
  frontend: '#2570de',
  api: '#0891b2',
  application: '#7c3aed',
  domain: '#9333ea',
  data: '#ea580c',
  infrastructure: '#db2777',
  external: '#6a7a7d'
}

export const METHOD_COLORS: Readonly<Record<string, string>> = {
  GET: '#0c7e53',
  POST: '#1c5abf',
  PUT: '#b97a08',
  PATCH: '#7c3aed',
  DELETE: '#c0392b',
  ANY: '#4d5c5f'
}

export const FALLBACK_COLOR = '#6a7a7d'
export const SELECTED_EDGE_COLOR = '#ab2165'
export const MUTED_OPACITY = 0.2

export const COLUMN_WIDTH = 300
export const ROW_HEIGHT = 96
export const NODE_WIDTH = 240

export function layerColor(layer: string): string {
  return LAYER_COLORS[layer] ?? FALLBACK_COLOR
}

export function methodColor(method: string): string {
  return METHOD_COLORS[method] ?? FALLBACK_COLOR
}
