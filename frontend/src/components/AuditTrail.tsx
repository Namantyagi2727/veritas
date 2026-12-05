import { useEffect, useState } from 'react'
import { getAudit } from '../api'
import { usd } from '../format'
import type { AuditEvent } from '../types'

// The nine flow steps, from the "Audit" table in docs/CONTRACT.md.
const STEPS = [
  'Investigation started',
  'Sources read',
  'Facts checked at the boundary',
  'Verdict computed by code',
  'Payout proposed by code',
  'Gate checked',
  'Investor approved',
  'Payout sent to the sandbox ledger',
  'Attack attempts',
]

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
const short = (hash: unknown) => (typeof hash === 'string' && hash.length > 12 ? `${hash.slice(0, 12)}…` : str(hash))

// One readable line per event. Payloads vary by type, so every field is optional here.
function describe(event: AuditEvent): string {
  const p = obj(event.payload)
  const fact = obj(p.fact)
  const milestone = str(p.milestone_id) || str(fact.milestone_id)
  const amount = typeof p.amount_usd === 'number' ? usd(p.amount_usd) : ''
  switch (event.type) {
    case 'investigation_started':
      return p.live_mode ? 'Run started with live searches.' : 'Run started on saved sources.'
    case 'sources_read': {
      const sources = Array.isArray(p.sources) ? p.sources.map(obj) : []
      return sources.length
        ? sources.map((s) => `${str(s.kind).replace(/_/g, ' ')} (sha256 ${short(s.sha256)})`).join(' · ')
        : 'Sources read.'
    }
    case 'fact_accepted':
      return `${milestone}: ${str(fact.status).replace(/_/g, ' ')}, from ${str(fact.source_kind).replace(/_/g, ' ')}. ${str(fact.quote)}`
    case 'fact_rejected':
      return `Rejected at the boundary${milestone ? ` (${milestone})` : ''}. ${str(p.reason)}`
    case 'verdict_computed':
      return `${milestone}: ${str(p.verdict)}`
    default: {
      const parts = [milestone, amount, str(p.proposal_id), str(p.approved_by) && `by ${str(p.approved_by)}`]
      return parts.filter(Boolean).join(' · ') || event.type.replace(/_/g, ' ')
    }
  }
}

// Only the latest run: everything from the last "investigation_started" onward.
function latestRun(events: AuditEvent[]): AuditEvent[] {
  const start = events.map((e) => e.type).lastIndexOf('investigation_started')
  return start === -1 ? events : events.slice(start)
}

export function AuditTrail({ dealId, refreshKey }: { dealId: string; refreshKey: number }) {
  const [events, setEvents] = useState<AuditEvent[] | null>(null)
  const [unavailable, setUnavailable] = useState(false)

  useEffect(() => {
    let stale = false
    getAudit(dealId)
      .then((all) => {
        if (stale) return
        setEvents(latestRun(Array.isArray(all) ? all : []))
        setUnavailable(false)
      })
      .catch(() => {
        if (!stale) setUnavailable(true)
      })
    return () => {
      stale = true
    }
  }, [dealId, refreshKey])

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
            Every step of the latest run, from the append-only log. Steps not reached yet stay gray.
          </p>
          <ol className="audit-steps">
            {STEPS.map((label, i) => {
              const stepEvents = events.filter((e) => e.step === i + 1)
              const reached = stepEvents.length > 0
              return (
                <li key={label} className={reached ? 'audit-step reached' : 'audit-step'}>
                  <span className="audit-num" aria-hidden="true">
                    {reached ? '✓' : i + 1}
                  </span>
                  <div className="audit-body">
                    <strong>{label}</strong>
                    {stepEvents.map((e) => (
                      <p key={e.id} className="audit-event">
                        <span className="audit-actor">{ACTOR_LABEL[e.actor] ?? e.actor}</span> {describe(e)}
                      </p>
                    ))}
                  </div>
                </li>
              )
            })}
          </ol>
        </>
      )}
    </section>
  )
}
