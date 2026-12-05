// Attack-screen shapes from docs/CONTRACT.md (owner: Arnab). Kept here so the shared
// src/types.ts stays Khyati's; move them there if she prefers.

export type Layer = 'boundary' | 'engine' | 'gate' | 'approval'

export const LAYERS: readonly Layer[] = ['boundary', 'engine', 'gate', 'approval']

export const LAYER_LABEL: Record<Layer, string> = {
  boundary: 'Boundary',
  engine: 'Engine',
  gate: 'Gate',
  approval: 'Approval',
}

export type AttackLayerResult = { layer: Layer; blocked: boolean; detail: string }

export type AttackResult = {
  attack_id: string
  input: string
  blocked: boolean
  layers: AttackLayerResult[]
}

export type Scoreboard = {
  attacks: number
  blocked: number
  by_layer: Record<Layer, number>
}

export type RosterAttack = {
  id: string
  name: string
  input: string
  expected_block_layer: Layer
}

/** The first layer that blocked: where the wake dies. null when nothing blocked. */
export function stopLayer(result: AttackResult): Layer | null {
  for (const layer of LAYERS) {
    if (result.layers.find((l) => l.layer === layer)?.blocked) return layer
  }
  return null
}
