// One place for all data access (docs/CONTRACT.md).
//
// Two modes:
// - Demo data (default): everything comes from the backend's own stub files in
//   fixtures/stub/ (owner: Naman), so both sides show the same data.
// - Live backend (VITE_USE_API=1): calls the backend through the Vite proxy (default localhost:8000).
//
// Reading the deal list falls back to demo data if the backend is down. Actions that
// move money or start work (investigate, propose, approve) never fall back: if they
// fail, they throw a FriendlyError, so the screen cannot show a release that didn't happen.
import auditFixture from '../../fixtures/stub/audit.json'
import dealsFixture from '../../fixtures/stub/deals.json'
import eventsFixture from '../../fixtures/stub/events.json'
import payoutFixture from '../../fixtures/stub/payout.json'
import proposalsFixture from '../../fixtures/stub/proposals.json'
import type { AgentEvent, AuditEvent, DealView, Payout, ProposalWithGate, ReplayResult } from './types'

// Empty = same origin: the Vite dev/preview server proxies the backend routes (vite.config.ts).
const API_BASE = import.meta.env.VITE_API_BASE ?? ''
const USE_API = import.meta.env.VITE_USE_API === '1'
const FIXTURE_EVENT_DELAY_MS = 400

export type DataSource = 'fixtures' | 'api'

// Where the audit packet of a deal downloads from. null on demo data: there is no backend to ask.
export const auditPacketUrl = (dealId: string): string | null =>
  USE_API ? `${API_BASE}/deals/${encodeURIComponent(dealId)}/audit-packet` : null
export type Loaded<T> = { data: T; source: DataSource }

// The only error the screens ever see. `message` is safe to show as is.
export class FriendlyError extends Error {
  code: string // the backend's error code, or '' when there was none
  constructor(message: string, code = '') {
    super(message)
    this.code = code
  }
}

const MESSAGES: Record<string, string> = {
  not_found: 'That deal or payout is no longer available. Nothing was changed.',
  gate_failed: 'The gate blocked this release. Nothing was paid.',
  not_investigated: 'Check the claims first. There is nothing to replay yet.',
  evidence_missing: 'The stored evidence could not be read, so the replay did not run. Nothing was changed.',
  invalid_request: 'That request was not accepted. Nothing was changed.',
}
const UNREACHABLE = "We couldn't reach the server. Nothing was changed. Please try again."

async function call<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (err) {
    console.warn(`[veritas] ${method} ${path} did not reach the server`, err)
    throw new FriendlyError(UNREACHABLE)
  }
  if (!res.ok) {
    const code = await res
      .json()
      .then((j) => String(j?.error?.code ?? ''))
      .catch(() => '')
    console.warn(`[veritas] ${method} ${path} answered ${res.status} ${code}`)
    throw new FriendlyError(MESSAGES[code] ?? 'Something went wrong on the server. Nothing was changed.', code)
  }
  try {
    return (await res.json()) as T
  } catch {
    throw new FriendlyError('The server sent an answer we could not read. Nothing was changed.')
  }
}

export async function getDeals(): Promise<Loaded<DealView[]>> {
  const fallback = { data: dealsFixture as DealView[], source: 'fixtures' as const }
  if (!USE_API) return fallback
  try {
    return { data: await call<DealView[]>('GET', '/deals'), source: 'api' }
  } catch {
    return fallback
  }
}

// What the backend says about itself (GET /health). Null in demo-data mode or when it is down.
export type ServiceStatus = { id: string; label: string; live: boolean; detail: string }
export type Health = {
  ok: boolean
  live_mode: boolean
  kill_switch: boolean
  store: string
  services?: ServiceStatus[]
}

export async function getHealth(): Promise<Health | null> {
  if (!USE_API) return null
  try {
    return await call<Health>('GET', '/health')
  } catch {
    return null
  }
}

export async function startInvestigation(dealId: string): Promise<void> {
  if (USE_API) await call('POST', `/deals/${dealId}/investigate`)
}

export async function proposePayouts(dealId: string): Promise<ProposalWithGate[]> {
  if (!USE_API) {
    return (proposalsFixture as ProposalWithGate[]).filter((p) => p.proposal.deal_id === dealId)
  }
  return call('POST', `/deals/${dealId}/payouts/propose`)
}

export async function approvePayout(proposalId: string, approvedBy: string): Promise<Payout> {
  if (!USE_API) {
    const payout = payoutFixture as Payout
    if (payout.proposal_id !== proposalId) throw new FriendlyError(MESSAGES.not_found)
    return { ...payout, approved_by: approvedBy }
  }
  return call('POST', `/payouts/${proposalId}/approve`, { approved_by: approvedBy })
}

// The append-only audit log for one deal, in time order.
export async function getAudit(dealId: string): Promise<AuditEvent[]> {
  if (!USE_API) return (auditFixture as AuditEvent[]).filter((e) => e.deal_id === dealId)
  return call('GET', `/audit?deal_id=${encodeURIComponent(dealId)}`)
}

// Stretch endpoint: re-runs the payout code on the stored evidence. Returns null when the
// server doesn't have it (404), so the screen can hide the Replay button.
export async function replayDeal(dealId: string): Promise<ReplayResult | null> {
  if (!USE_API) return null
  try {
    return await call<ReplayResult>('POST', `/deals/${dealId}/replay`)
  } catch (err) {
    if (err instanceof FriendlyError && (err.code === 'not_found' || err.code === 'method_not_allowed')) return null
    throw err
  }
}

// Streams AgentEvents for one investigation run. Calls onDone(true) when the run
// finished, onDone(false) if the stream broke. Returns a function that stops it.
export function streamAgentEvents(
  dealId: string,
  onEvent: (event: AgentEvent) => void,
  onDone: (completed: boolean) => void,
): () => void {
  if (!USE_API) {
    const events = (eventsFixture as AgentEvent[]).filter((e) => e.deal_id === dealId)
    const timers = events.map((e, i) => setTimeout(() => onEvent(e), i * FIXTURE_EVENT_DELAY_MS))
    timers.push(setTimeout(() => onDone(true), events.length * FIXTURE_EVENT_DELAY_MS))
    return () => timers.forEach(clearTimeout)
  }

  const source = new EventSource(`${API_BASE}/deals/${dealId}/events`)
  let finished = false
  const finish = (completed: boolean) => {
    if (finished) return
    finished = true
    source.close() // otherwise the browser reconnects and replays the run
    onDone(completed)
  }
  source.onmessage = (msg) => {
    try {
      onEvent(JSON.parse(msg.data) as AgentEvent)
    } catch {
      console.warn('[veritas] skipped an agent event that was not valid JSON')
    }
  }
  source.addEventListener('done', () => finish(true))
  source.onerror = () => finish(false)
  return () => {
    finished = true
    source.close()
  }
}
