'use client'

import { getMessages } from '@/shared/i18n'

import { layerColor, methodColor } from '../model/appearance'
import type { GraphFilters } from '../model/filters'
import { layerLabel } from '../model/labels'
import type { Confidence, GraphGroup } from '../model/types'

const CONFIDENCES: readonly Confidence[] = ['verified', 'inferred', 'unknown']

type FilterPanelProps = {
  layers: readonly string[]
  methods: readonly string[]
  groups: readonly GraphGroup[]
  filters: GraphFilters
  onToggleLayer: (layer: string) => void
  onToggleMethod: (method: string) => void
  onToggleConfidence: (confidence: Confidence) => void
  onToggleGroup: (group: string) => void
}

type OptionProps = {
  label: string
  checked: boolean
  color?: string
  onChange: () => void
}

function FilterOption({ label, checked, color, onChange }: OptionProps) {
  return (
    <label className="flex min-h-tap cursor-pointer items-center gap-2 text-sm text-text">
      <input type="checkbox" checked={checked} onChange={onChange} className="h-4 w-4 accent-magenta-60" />
      {color ? <span aria-hidden="true" className="h-3 w-3 rounded-sm" style={{ backgroundColor: color }} /> : null}
      <span>{label}</span>
    </label>
  )
}

export function FilterPanel(props: FilterPanelProps) {
  const messages = getMessages().docsDiagram
  const { filters } = props

  return (
    <div className="space-y-4">
      <fieldset>
        <legend className="mb-1 text-sm font-semibold text-text">{messages.layersFilter}</legend>
        {props.layers.map((layer) => (
          <FilterOption
            key={layer}
            label={layerLabel(messages, layer)}
            color={layerColor(layer)}
            checked={!filters.hiddenLayers.has(layer)}
            onChange={() => props.onToggleLayer(layer)}
          />
        ))}
      </fieldset>
      {props.methods.length > 0 ? (
        <fieldset>
          <legend className="mb-1 text-sm font-semibold text-text">{messages.methodsFilter}</legend>
          {props.methods.map((method) => (
            <FilterOption
              key={method}
              label={method}
              color={methodColor(method)}
              checked={!filters.hiddenMethods.has(method)}
              onChange={() => props.onToggleMethod(method)}
            />
          ))}
        </fieldset>
      ) : null}
      <fieldset>
        <legend className="mb-1 text-sm font-semibold text-text">{messages.confidenceFilter}</legend>
        {CONFIDENCES.map((confidence) => (
          <FilterOption
            key={confidence}
            label={messages.confidenceLevels[confidence]}
            checked={!filters.hiddenConfidences.has(confidence)}
            onChange={() => props.onToggleConfidence(confidence)}
          />
        ))}
      </fieldset>
      <fieldset>
        <legend className="mb-1 text-sm font-semibold text-text">{messages.groupsFilter}</legend>
        {props.groups.map((group) => (
          <FilterOption
            key={group.id}
            label={group.label}
            checked={!filters.hiddenGroups.has(group.id)}
            onChange={() => props.onToggleGroup(group.id)}
          />
        ))}
      </fieldset>
    </div>
  )
}
