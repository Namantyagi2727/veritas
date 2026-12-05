// Display pieces for the deal page. Nothing here decides anything: verdicts and amounts
// come from the backend, and the term sheet's rules are read from policy/terms.json (owner: Eli).
import { useEffect, useRef, useState } from 'react'
import terms from '../../../policy/terms.json'
import { isOfficial, usd } from '../format'
import type { AgentEvent, AgentLane, ClaimVerdict, DealView, Milestone, Verdict } from '../types'

// A number that counts to its new value, so a release is seen and not just swapped in.
export function useCountUp(value: number, ms = 700): number {
  const [shown, setShown] = useState(value)
  const from = useRef(value)
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || from.current === value) {
      from.current = value
      setShown(value)
      return
    }
    const start = performance.now()
    const a = from.current
    let frame = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / ms)
      const eased = 1 - Math.pow(1 - t, 3)
      setShown(Math.round(a + (value - a) * eased))
      if (t < 1) frame = requestAnimationFrame(tick)
      else from.current = value
    }
    frame = requestAnimationFrame(tick)
    // Frames stop in a hidden tab, so the final value is also set by a timer: the number
    // on screen can never stay behind the real one.
    const settle = window.setTimeout(() => {
      from.current = value
      setShown(value)
    }, ms + 100)
    return () => {
      cancelAnimationFrame(frame)
      window.clearTimeout(settle)
    }
  }, [value, ms])
  return shown
}

/* ---------- Where the deal stands: four steps ---------- */

export type Stage = 0 | 1 | 2 | 3 | 4 // number of steps completed

const STEPS = [
  { title: 'Check the record', by: 'AI agents quote it' },
  { title: 'Verdict', by: 'Code decides' },
  { title: 'Approval', by: 'The investor signs off' },
  { title: 'Release', by: 'Sandbox ledger' },
]

export function Steps({ done, running }: { done: Stage; running: boolean }) {
  return (
    <ol className="steps" aria-label="Where this deal stands">
      {STEPS.map((s, i) => {
        const state = i < done ? 'done' : i === done ? (running && i === 0 ? 'active busy' : 'active') : 'todo'
        return (
          <li key={s.title} className={`step ${state}`}>
            <span className="step-num" aria-hidden="true">
              {i < done ? '✓' : i + 1}
            </span>
            <span className="step-text">
              <strong>{s.title}</strong>
              <span>{s.by}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/* ---------- The funding, one segment per milestone ---------- */

export type TrancheState = 'released' | 'ready' | 'blocked' | Verdict | 'unchecked'

const TRANCHE_WORD: Record<TrancheState, string> = {
  released: 'Released',
  ready: 'Ready, waits for approval',
  blocked: 'Blocked by the gate',
  confirmed: 'Confirmed',
  unproven: 'Locked · not proven yet',
  contradicted: 'Locked · contradicted by the record',
  unchecked: 'Locked · not checked yet',
}

export function TrancheBar({
  deal,
  stateOf,
  amountOf,
  onSelect,
}: {
  deal: DealView
  stateOf: (m: Milestone) => TrancheState
  amountOf: (m: Milestone) => number
  onSelect: (milestoneId: string) => void
}) {
  return (
    <ul className="tranches">
      {deal.milestones.map((m) => {
        const state = stateOf(m)
        return (
          <li key={m.id} style={{ flexGrow: m.share_pct, flexBasis: 0 }}>
            <button className={`tranche ${state}`} onClick={() => onSelect(m.id)} title="Show the evidence">
              <span className="tranche-fill" aria-hidden="true" />
              <span className="tranche-amount amount">{usd(amountOf(m))}</span>
              <span className="tranche-name">{m.description}</span>
              <span className="tranche-state">{TRANCHE_WORD[state]}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

/* ---------- Agent activity, one lane per agent ---------- */

const LANES: { lane: AgentLane; name: string; role: string }[] = [
  { lane: 'investigator', name: 'Investigator', role: 'Finds and reads the sources' },
  { lane: 'extractor_a', name: 'Extractor', role: 'Returns exact quotes' },
  { lane: 'skeptic', name: 'Skeptic', role: 'Looks for what contradicts the claim' },
]

// A registry field path is long; in a lane card keep its last part so the value stays in view
// ("…pValue: 0.2441"). The evidence panel and the audit trail show the full path.
const shortPaths = (msg: string) =>
  msg.replace(/[\w[\]=]+(?:\.[\w[\]=]+){2,}/g, (path) => `…${path.split('.').pop()}`)

export function AgentLanes({
  events,
  searchHits,
  running,
  finished,
}: {
  events: Partial<Record<AgentLane, AgentEvent>>
  searchHits?: AgentEvent | null // what the search returned; stays under the investigator's latest line
  running: boolean
  finished: boolean
}) {
  const latest = Object.values(events).reduce<AgentEvent | null>((a, e) => (!a || e.ts >= a.ts ? e : a), null)
  return (
    <div className="lanes" aria-live="polite">
      {LANES.map(({ lane, name, role }) => {
        const e = events[lane]
        const live = running && latest?.lane === lane
        const hits = lane === 'investigator' && searchHits && searchHits.msg !== e?.msg ? searchHits : null
        return (
          <div key={lane} className={`lane${e ? ' has-event' : ''}${live ? ' live' : ''}${e?.level === 'block' ? ' dropped' : ''}`}>
            <span className="lane-head">
              <span className="lane-dot" aria-hidden="true" />
              <strong>{name}</strong>
              <span className="lane-role">AI agent</span>
            </span>
            <span className="lane-msg" title={e?.msg}>
              {e ? shortPaths(e.msg) : running ? 'Waiting…' : role}
            </span>
            {hits && (
              <span className="lane-msg lane-note" title={hits.msg}>
                {hits.msg}
              </span>
            )}
          </div>
        )
      })}
      <div className={`lane code${finished ? ' has-event' : ''}`}>
        <span className="lane-head">
          <span className="lane-dot" aria-hidden="true" />
          <strong>Payout engine</strong>
          <span className="lane-role">Code, not AI</span>
        </span>
        <span className="lane-msg">
          {finished
            ? 'Verdicts and amounts computed from the registry fields and the term sheet.'
            : 'Reads the registry fields and the term sheet. The agents cannot set a verdict or an amount.'}
        </span>
      </div>
    </div>
  )
}

/* ---------- What the term sheet requires, next to what the record says ---------- */

type Rule = { field: string; op: string; value: unknown }
type TermMilestone = { id: string; proof?: { registry_check?: { all?: Rule[] } } }

const sheet = terms as unknown as { deal_id: string; milestones: TermMilestone[] }

const lastPart = (field: string) => field.split('.').pop() ?? field

function requirement(rule: Rule): string {
  if (rule.op === 'p_below') return `below ${String(rule.value)}`
  if (rule.op === 'in' && Array.isArray(rule.value)) return rule.value.join(' or ')
  return String(rule.value)
}

// The record's value for a rule: the official quote that is exactly "<field>: <value>".
function recordValue(rule: Rule, verdict: ClaimVerdict): string | null {
  const prefix = `${rule.field}: `
  const fact = verdict.facts.find((f) => isOfficial(f.source_kind) && f.quote.startsWith(prefix))
  return fact ? fact.quote.slice(prefix.length) : null
}

function Meter({ limit, value }: { limit: number; value: number }) {
  const max = Math.max(value * 1.25, limit * 4)
  const pct = (n: number) => `${Math.min(100, (n / max) * 100)}%`
  const over = value >= limit
  return (
    <div className={over ? 'meter over' : 'meter under'} role="img" aria-label={`Record value ${value}, term sheet limit ${limit}`}>
      <div className="meter-track">
        <span className="meter-ok" style={{ width: pct(limit) }} />
        <span className="meter-limit" style={{ left: pct(limit) }}>
          <em>limit {limit}</em>
        </span>
        <span className="meter-value" style={{ left: pct(value) }}>
          <em>record {value}</em>
        </span>
      </div>
    </div>
  )
}

export function TermCheck({ deal, milestone, verdict }: { deal: DealView; milestone: Milestone; verdict?: ClaimVerdict }) {
  if (!verdict || sheet.deal_id !== deal.id) return null
  const rules = sheet.milestones.find((m) => m.id === milestone.id)?.proof?.registry_check?.all ?? []
  const rows = rules.flatMap((rule) => {
    const value = recordValue(rule, verdict)
    return value === null ? [] : [{ rule, value }]
  })
  if (rows.length === 0) return null
  return (
    <div className="termcheck">
      <h3 className="eyebrow">Term sheet against the record</h3>
      {rows.map(({ rule, value }) => {
        const limit = rule.op === 'p_below' && typeof rule.value === 'number' ? rule.value : null
        const number = Number(value)
        return (
          <div key={rule.field} className="termrow">
            <div className="termrow-line">
              <code>{lastPart(rule.field)}</code>
              <span>
                <span className="quiet">Term sheet requires</span> <strong>{requirement(rule)}</strong>
              </span>
              <span>
                <span className="quiet">Registry record says</span> <strong className="amount">{value}</strong>
              </span>
            </div>
            {limit !== null && Number.isFinite(number) && <Meter limit={limit} value={number} />}
          </div>
        )
      })}
      <p className="quiet">The verdict is computed by the payout engine from these registry fields.</p>
    </div>
  )
}
