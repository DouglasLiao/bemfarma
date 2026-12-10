import { getMessages } from '@/shared/i18n'

import { SELECTED_EDGE_COLOR, layerColor } from '../model/appearance'
import { layerLabel } from '../model/labels'

type LegendProps = {
  layers: readonly string[]
}

export function Legend({ layers }: LegendProps) {
  const messages = getMessages().docsDiagram

  return (
    <section aria-labelledby="architecture-legend" className="space-y-2 text-sm text-text">
      <h2 id="architecture-legend" className="font-semibold">
        {messages.legend}
      </h2>
      <ul className="space-y-1">
        {layers.map((layer) => (
          <li key={layer} className="flex items-center gap-2">
            <span aria-hidden="true" className="h-3 w-6 rounded-sm" style={{ backgroundColor: layerColor(layer) }} />
            {layerLabel(messages, layer)}
          </li>
        ))}
      </ul>
      <ul className="space-y-1">
        <li className="flex items-center gap-2">
          <svg aria-hidden="true" width="24" height="6"><line x1="0" y1="3" x2="24" y2="3" stroke="currentColor" strokeWidth="2" /></svg>
          {messages.legendVerified}
        </li>
        <li className="flex items-center gap-2">
          <svg aria-hidden="true" width="24" height="6"><line x1="0" y1="3" x2="24" y2="3" stroke="currentColor" strokeWidth="2" strokeDasharray="6 4" /></svg>
          {messages.legendInferred}
        </li>
        <li className="flex items-center gap-2">
          <svg aria-hidden="true" width="24" height="6"><line x1="0" y1="3" x2="24" y2="3" stroke={SELECTED_EDGE_COLOR} strokeWidth="3" /></svg>
          {messages.legendFocus}
        </li>
      </ul>
      <p className="text-xs text-text-muted">{messages.colorNote}</p>
    </section>
  )
}
