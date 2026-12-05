import { auditPacketUrl } from '../api'
import { SOURCE_LABEL, usd } from '../format'
import { Replay } from './Replay'
import type { AuditEvent, DealView } from '../types'

// The stages of a deal's flow, and the audit event types that belong to each
// ("Audit log" table in docs/CONTRACT.md). AuditEvent.step is only a running number.
const STAGES: { label: string; types: string[] }[] = [
  { label: 'Investigation started', types: ['investigation_started'] },
  { label: 'Sources read', types: ['sources_read'] },
  { label: 'Facts checked at the boundary', types: ['fact_accepted', 'fact_rejected'] },
  { label: 'Verdict computed by code', types: ['verdict_computed'] },
  { label: 'Payout proposed by code', types: ['payout_proposed'] },
  { label: 'Gate checked', types: ['gate_checked', 'payout_blocked'] },
  { label: 'Investor approved', types: ['payout_approved'] },
  { label: 'Payout sent to the sandbox ledger', types: ['payout_sent'] },
  { label: 'Attack attempts', types: ['attack_blocked', 'attack_passed'] },
  { label: 'Kill switch', types: ['kill_switch_changed'] },
]

const KEPT = new Set(['Investor approved', 'Payout sent to the sandbox ledger', 'Attack attempts', 'Kill switch'])

const ACTOR_LABEL: Record<string, string> = {
  'human:investor': 'Investor',
  'agent:investigator': 'Agent',
  'code:payout': 'Code',
  gate: 'Gate',
  attack: 'Attack',
}

const str = (v: unknown) => (typeof v === 'string' || typeof v === 'number' ? String(v) : '')
const obj = (v: unknown): Record<string, unknown> =>
  v !== null && typeof v === 'object' ? (v as Record<string, unknown>) : {}
const words = (v: unknown) => str(v).replace(/_/g, ' ')
const kind = (v: unknown) => (SOURCE_LABEL as Record<string, string>)[str(v)]?.toLowerCase() ?? words(v)
const money = (v: unknown) => (typeof v === 'number' ? usd(v) : '')
const short = (hash: unknown) => (typeof hash === 'string' && hash.length > 12 ? `${hash.slice(0, 12)}…` : str(hash))
const join = (...parts: string[]) => parts.filter(Boolean).join(' · ')

// One readable line per event. Payloads vary by type, so every field is optional here.
function describe(event: AuditEvent, name: (milestoneId: unknown) => string, person: (id: unknown) => string): string {
  const p = obj(event.payload)
  switch (event.type) {
    case 'investigation_started':
      return p.live_mode ? 'Run started with live searches.' : 'Run started on saved sources.'
    case 'sources_read': {
      const sources = Array.isArray(p.sources) ? p.sources.map(obj) : []
      return sources.length
        ? sources.map((s) => `${kind(s.kind)} (sha256 ${short(s.sha256)})`).join(' · ')
        : 'Sources read.'
    }
    case 'fact_accepted': {
      const fact = obj(p.fact)
      return `${name(fact.milestone_id)}: ${words(fact.status)}, from the ${kind(fact.source_kind)}. ${str(fact.quote)}`
    }
    case 'fact_rejected':
      return join('Refused at the boundary', str(obj(p.fact).milestone_id), str(p.reason))
    case 'verdict_computed':
      return join(`${name(p.milestone_id)}: ${words(p.verdict)}`, words(p.reason_code), p.sha256 ? `record sha256 ${short(p.sha256)}` : '')
    case 'payout_proposed': {
      const proposal = obj(p.proposal)
      return join(name(proposal.milestone_id), money(proposal.amount_usd), `to ${str(proposal.payee_account_id)}`, str(proposal.computed_by))
    }
    case 'gate_checked':
    case 'payout_blocked': {
      const gate = obj(p.gate)
      const checks = Array.isArray(gate.checks) ? gate.checks.map(obj) : []
      const failed = checks.filter((c) => c.passed === false)
      return failed.length
        ? `Blocked: ${failed.map((c) => `${words(c.name)} (${str(c.detail)})`).join('; ')}`
        : `Passed ${checks.length} of ${checks.length} checks`
    }
    case 'payout_approved':
      return `Approved by ${person(p.approved_by)}`
    case 'payout_sent': {
      const payout = obj(p.payout)
      return join(money(payout.amount_usd), `to ${str(payout.payee_account_id)}`, `${str(payout.ledger)} ledger`)
    }
    case 'attack_blocked':
      return join(str(p.attack_id), `blocked first at the ${words(p.first_blocking_layer)} layer`)
    case 'kill_switch_changed':
      return p.on ? 'Turned on: nothing can be released.' : 'Turned off.'
    case 'attack_passed':
      return join(str(p.attack_id), 'not blocked')
    default:
      return words(event.type)
  }
}

// Only the latest run: everything from the last "investigation_started" onward.
function latestRun(events: AuditEvent[]): AuditEvent[] {
  const start = events.map((e) => e.type).lastIndexOf('investigation_started')
  return start === -1 ? events : events.slice(start)
}

export function AuditTrail({
  deal,
  events,
  unavailable,
}: {
  deal: DealView
  events: AuditEvent[] | null
  unavailable: boolean
}) {
  const run = latestRun(events ?? [])
  const all = events ?? []
  const packetUrl = auditPacketUrl(deal.id)
  const person = (id: unknown) => (id === deal.investor.id ? deal.investor.name : str(id))
  const name = (milestoneId: unknown) =>
    deal.milestones.find((m) => m.id === milestoneId)?.description ?? str(milestoneId)
  return (
    <section className="card audit-panel">
      <h2 className="eyebrow">Audit trail</h2>
      {unavailable ? (
        <p className="quiet">The audit trail isn't available right now.</p>
      ) : events === null ? (
        <p className="quiet">Reading the audit log…</p>
      ) : (
        <>
          <p className="quiet">
            Every step since the latest check, from the append-only log. Steps not reached yet stay gray.
          </p>
          <ol className="audit-steps">
            {STAGES.map((stage, i) => {
              // Approval, payout and attacks are kept from earlier checks: a later check does not undo them.
              const pool = KEPT.has(stage.label) ? all : run
              const lines = new Set<string>()
              const stageEvents = pool
                .filter((e) => stage.types.includes(e.type))
                .filter((e) => {
                  const line = describe(e, name, person)
                  return lines.has(line) ? false : (lines.add(line), true)
                })
              const reached = stageEvents.length > 0
              // A gate line that says Blocked never gets a tick, whichever event type carried it.
              const last = stageEvents.at(-1)
              const blocked =
                last !== undefined && (last.type === 'payout_blocked' || describe(last, name, person).startsWith('Blocked'))
              return (
                <li key={stage.label} className={blocked ? 'audit-step reached held' : reached ? 'audit-step reached' : 'audit-step'}>
                  <span className="audit-num" aria-hidden="true">
                    {blocked ? '!' : reached ? '✓' : i + 1}
                  </span>
                  <div className="audit-body">
                    <strong>{stage.label}</strong>
                    {stageEvents.map((e) => (
                      <p key={e.id} className="audit-event">
                        <span className="audit-actor">{ACTOR_LABEL[e.actor] ?? e.actor}</span> {describe(e, name, person)}
                      </p>
                    ))}
                  </div>
                </li>
              )
            })}
          </ol>
          {run.some((e) => e.type === 'payout_proposed') && <Replay dealId={deal.id} name={name} />}
          {packetUrl && all.length > 0 && (
            <p className="audit-download">
              <a href={packetUrl} download={`veritas-audit-${deal.id}.json`}>
                Download audit packet
              </a>{' '}
              <span className="quiet">One JSON file: verdicts, quotes, source hashes, ledger rows and this log.</span>
            </p>
          )}
        </>
      )}
    </section>
  )
}
