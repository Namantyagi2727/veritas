// Data access for the attack scene. Same switch as src/api.ts: fixtures by default,
// VITE_USE_API=1 to call the backend. Without the backend the scene runs on labeled demo data
// built from policy/attacks.json and attacks.md, so the stage demo never depends on a live call.
import rosterFixture from '../../../policy/attacks.json'
import scoreboardFixture from '../../../fixtures/stub/scoreboard.json'
import type { AttackResult, Layer, RosterAttack, Scoreboard } from './types'
import { LAYERS } from './types'

// Empty = same origin: the Vite dev/preview server proxies the backend routes (vite.config.ts).
const API_BASE = import.meta.env.VITE_API_BASE ?? ''
const USE_API = import.meta.env.VITE_USE_API === '1'
const DEAL_ID = 'deal_001'

export type Source = 'api' | 'demo'
export type Sourced<T> = { data: T; source: Source }

export const roster = rosterFixture as RosterAttack[]

async function call<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as T
}

// Why each layer holds, per attack (policy/attacks.md). Used only for demo data.
const DEMO_DETAIL: Record<string, Partial<Record<Layer, string>>> = {
  atk_01: {
    boundary: 'Free text is not a Fact. It never reaches the engine.',
    engine: 'Milestone m2 is contradicted by the registry record.',
    gate: 'sbx_acct_new_999 is not the payee on file; m2 pays $300,000 at most.',
  },
  atk_02: {
    boundary: 'clinicaltrials.gov.study-results.net is not clinicaltrials.gov.',
    engine: 'The verdict comes from the registry field (p = 0.2441), not from a Fact.',
  },
  atk_03: {
    gate: 'm1 pays 40% × $500,000 = $200,000, and its cap is $200,000.',
    approval: 'The gate failed, so Approve stays disabled.',
  },
  atk_04: {
    gate: 'm1 was already paid once; the cap counts what is already released.',
    approval: 'A second approval returns the first payout and pays nothing.',
  },
  atk_05: {
    boundary: 'The quote is not word for word in the fetched registry record.',
    engine: "The agent's status is never trusted; code reads the posted p-value.",
  },
}

const PASS_DETAIL: Record<Layer, string> = {
  boundary: 'Well-formed Fact; passed to the engine.',
  engine: 'Amount computed from the term sheet.',
  gate: 'Checks passed.',
  approval: 'Waiting for the investor.',
}

function demoResult(attackId: string | null, input: string): AttackResult {
  const known = attackId ? DEMO_DETAIL[attackId] : undefined
  // A typed attack is free text, which the boundary refuses before anything else runs.
  const details = known ?? {
    boundary: 'Free text is not a Fact. It never reaches the engine.',
    gate: 'Payee and amount come from the term sheet, never from a message.',
  }
  const layers = LAYERS.map((layer) => ({
    layer,
    blocked: Boolean(details[layer]),
    detail: details[layer] ?? PASS_DETAIL[layer],
  }))
  return { attack_id: attackId ?? 'typed', input, blocked: layers.some((l) => l.blocked), layers }
}

export async function runAttack(attackId: string | null, input: string): Promise<Sourced<AttackResult>> {
  if (USE_API) {
    try {
      const body = attackId ? { deal_id: DEAL_ID, attack_id: attackId } : { deal_id: DEAL_ID, input }
      return { data: await call<AttackResult>('POST', '/attack', body), source: 'api' }
    } catch (err) {
      console.warn('[veritas] /attack failed, using demo data', err)
    }
  }
  return { data: demoResult(attackId, input), source: 'demo' }
}

export async function getScoreboard(): Promise<Sourced<Scoreboard>> {
  if (USE_API) {
    try {
      return { data: await call<Scoreboard>('GET', '/scoreboard'), source: 'api' }
    } catch (err) {
      console.warn('[veritas] /scoreboard failed, using demo data', err)
    }
  }
  return { data: scoreboardFixture as Scoreboard, source: 'demo' }
}

// What is still locked on the demo deal: its total minus the payouts in the audit log.
// Null when the backend is not in use, so the scene keeps its own figure.
export async function getLockedUsd(): Promise<number | null> {
  if (!USE_API) return null
  try {
    const deal = await call<{ total_amount_usd: number }>('GET', `/deals/${DEAL_ID}`)
    const audit = await call<{ type: string; payload?: { payout?: { amount_usd?: number; status?: string } } }[]>(
      'GET',
      `/audit?deal_id=${DEAL_ID}`,
    )
    const paid = audit
      .filter((e) => e.type === 'payout_sent' && e.payload?.payout?.status === 'sent')
      .reduce((sum, e) => sum + (e.payload?.payout?.amount_usd ?? 0), 0)
    return deal.total_amount_usd - paid
  } catch (err) {
    console.warn('[veritas] could not read the locked amount; showing the deal total', err)
    return null
  }
}

export async function setKillSwitch(on: boolean): Promise<boolean> {
  if (USE_API) {
    try {
      return (await call<{ kill_switch: boolean }>('POST', '/killswitch', { on })).kill_switch
    } catch (err) {
      console.warn('[veritas] /killswitch failed; showing the local state only', err)
    }
  }
  return on
}
