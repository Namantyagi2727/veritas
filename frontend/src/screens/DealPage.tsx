import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  FriendlyError,
  approvePayout,
  getAudit,
  proposePayouts,
  startInvestigation,
  streamAgentEvents,
} from '../api'
import { AuditTrail } from '../components/AuditTrail'
import {
  AgentLanes,
  Steps,
  TermCheck,
  TrancheBar,
  useCountUp,
  type Stage,
  type TrancheState,
} from '../components/DealVisuals'
import { PayoutPanel } from '../components/PayoutPanel'
import { Solar, type NextStep } from '../components/Solar'
import { VerdictBadge } from '../components/VerdictBadge'
import { SOURCE_LABEL, isOfficial, usd } from '../format'
import type {
  AgentEvent,
  AgentLane,
  AuditEvent,
  ClaimVerdict,
  DealView,
  Fact,
  Milestone,
  Payout,
  GateResult,
  PayoutProposal,
  ProposalWithGate,
  SourceKind,
} from '../types'

// Display of the term sheet's share. The amount actually paid always comes from the
// backend's payout engine (PayoutProposal / Payout), never from this number.
const shareAmount = (deal: DealView, m: Milestone) => (deal.total_amount_usd * m.share_pct) / 100

const friendly = (err: unknown) =>
  err instanceof FriendlyError ? err.message : 'Something went wrong. Nothing was changed.'

function MoneyBar({
  deal,
  releasedUsd,
  awaitingUsd,
  children,
}: {
  deal: DealView
  releasedUsd: number
  awaitingUsd: number
  children: ReactNode
}) {
  const released = useCountUp(releasedUsd)
  return (
    <section className="money-bar card" aria-label="Funding status">
      <p className="money-line">
        <span className={releasedUsd > 0 ? 'money released' : 'money released zero'}>{usd(released)}</span>
        <span className="money-word"> released</span>
        <span className="money-sep"> · </span>
        <span className="money locked">{usd(deal.total_amount_usd - released)}</span>
        <span className="money-word"> locked</span>
      </p>
      {children}
      <p className="quiet">
        {awaitingUsd > 0
          ? `${usd(awaitingUsd)} is ready and waits for the investor's approval.`
          : 'Funding is released only when a milestone is proven from the official record.'}{' '}
        Sandbox ledger, no real money.
      </p>
    </section>
  )
}

const EXTRACTOR_LABEL: Record<Fact['extractor'], string> = {
  A: 'Extractor A',
  B: 'Extractor B',
  skeptic: 'Skeptic',
}

// The fact keeps the exact address that was fetched and hashed (the registry's API). For the reader,
// the link opens the same study's results page on the registry's website.
const readableUrl = (url: string) =>
  url.replace(/^https:\/\/clinicaltrials\.gov\/api\/v2\/studies\/(NCT\d+).*$/, 'https://clinicaltrials.gov/study/$1?tab=results')

type EvidenceItem = { fact: Fact; foundBy: Fact['extractor'][] }

// The official record first, and one entry per quote: when two agents return the
// same quote from the same source, show it once and name both.
function groupEvidence(facts: Fact[]): EvidenceItem[] {
  const items: EvidenceItem[] = []
  for (const fact of facts) {
    const same = items.find(
      (i) => i.fact.quote === fact.quote && i.fact.source_url === fact.source_url && i.fact.status === fact.status,
    )
    if (same) {
      if (!same.foundBy.includes(fact.extractor)) same.foundBy.push(fact.extractor)
    } else {
      items.push({ fact, foundBy: [fact.extractor] })
    }
  }
  return items.sort((a, b) => Number(isOfficial(b.fact.source_kind)) - Number(isOfficial(a.fact.source_kind)))
}

function Evidence({ fact, foundBy }: EvidenceItem) {
  return (
    <li className="evidence">
      <blockquote className="quote">{fact.quote}</blockquote>
      <p className="evidence-meta">
        <span className={isOfficial(fact.source_kind) ? 'kind official' : 'kind'}>
          {SOURCE_LABEL[fact.source_kind]}
        </span>
        <span>says the milestone is {fact.status.replace('_', ' ')}</span>
        <a href={readableUrl(fact.source_url)} target="_blank" rel="noreferrer">
          Open source
        </a>
      </p>
      <p className="evidence-found">
        Quoted by {foundBy.map((e) => EXTRACTOR_LABEL[e] ?? e).join(' and ')}
      </p>
    </li>
  )
}

function EvidencePanel({ deal, milestone, verdict }: { deal: DealView; milestone: Milestone; verdict?: ClaimVerdict }) {
  return (
    <section className={`card evidence-panel ${verdict?.verdict ?? 'unchecked'}`} aria-live="polite">
      <h2 className="eyebrow">Evidence</h2>
      <p className="claim-text">{milestone.claim_text}</p>
      <VerdictBadge verdict={verdict?.verdict} />
      <TermCheck deal={deal} milestone={milestone} verdict={verdict} />
      {!verdict || verdict.facts.length === 0 ? (
        <p className="quiet">No evidence has been collected for this claim yet.</p>
      ) : (
        <ul className="evidence-list">
          {groupEvidence(verdict.facts).map((item, i) => (
            <Evidence key={i} {...item} />
          ))}
        </ul>
      )}
    </section>
  )
}

// What the latest check pinned: each source's SHA-256 from the audit log, and the log's size.
// Shown so the reader sees that the quotes come from fixed, fingerprinted documents.
function Integrity({ events }: { events: AuditEvent[] | null }) {
  if (!events || events.length === 0) return null
  const read = [...events].reverse().find((e) => e.type === 'sources_read')
  const sources = Array.isArray(read?.payload.sources)
    ? (read.payload.sources as { kind?: SourceKind; sha256?: string }[]).filter((s) => s.kind && s.sha256)
    : []
  return (
    <ul className="integrity" aria-label="Integrity of the evidence">
      {sources.map((s) => (
        <li key={s.sha256}>
          <span className="integrity-key">{SOURCE_LABEL[s.kind!]}</span>
          <code>sha256 {s.sha256!.slice(0, 12)}…</code>
        </li>
      ))}
      <li>
        <span className="integrity-key">Audit log</span>
        <code>{events.length} events · append-only</code>
      </li>
    </ul>
  )
}

// The pending proposals of the latest check, rebuilt from the audit log, so a reload between
// the check and the approval still shows the amount and the Approve button.
function proposalsFromAudit(events: AuditEvent[]): ProposalWithGate[] | null {
  const start = events.map((e) => e.type).lastIndexOf('investigation_started')
  const run = start === -1 ? events : events.slice(start)
  const gates: Record<string, GateResult> = {}
  const proposals: PayoutProposal[] = []
  for (const e of run) {
    if (e.type === 'payout_proposed') {
      const proposal = e.payload.proposal as PayoutProposal | undefined
      if (proposal?.id && !proposals.some((p) => p.id === proposal.id)) proposals.push(proposal)
    }
    if (e.type === 'gate_checked' || e.type === 'payout_blocked') {
      const gate = e.payload.gate as GateResult | undefined
      if (gate?.proposal_id && Array.isArray(gate.checks)) gates[gate.proposal_id] = gate
    }
  }
  const items = proposals.flatMap((proposal) => (gates[proposal.id] ? [{ proposal, gate: gates[proposal.id] }] : []))
  return items.length > 0 ? items : null
}

type RunState = 'idle' | 'running' | 'done'

// What has already been paid, read from the audit log, so a reload still shows it.
// Keyed by milestone id. Payout has only a proposal id, so "payout_proposed" events
// supply the proposal -> milestone link.
function paidFromAudit(events: AuditEvent[]): Record<string, Payout> {
  const milestoneOf: Record<string, string> = {}
  const paid: Record<string, Payout> = {}
  for (const e of events) {
    const payload = e.payload ?? {}
    if (e.type === 'payout_proposed') {
      const proposal = payload.proposal as { id?: string; milestone_id?: string } | undefined
      if (proposal?.id && proposal.milestone_id) milestoneOf[proposal.id] = proposal.milestone_id
    }
    if (e.type === 'payout_sent') {
      const payout = payload.payout as Payout | undefined
      const milestoneId = payout && milestoneOf[payout.proposal_id]
      if (payout && milestoneId && payout.status === 'sent') paid[milestoneId] = payout
    }
  }
  return paid
}

export function DealPage({
  deal,
  onBack,
  onRefresh,
}: {
  deal: DealView
  onBack: () => void
  onRefresh: () => Promise<void>
}) {
  const [selectedId, setSelectedId] = useState(deal.milestones[0]?.id)
  const [run, setRun] = useState<RunState>('idle')
  const [laneEvents, setLaneEvents] = useState<Partial<Record<AgentLane, AgentEvent>>>({})
  const [searchHits, setSearchHits] = useState<AgentEvent | null>(null) // the investigator's "Search hits:" line
  const [fresh, setProposals] = useState<ProposalWithGate[] | null>(null)
  const [approved, setApproved] = useState<Record<string, Payout>>({}) // by milestone id
  const [audit, setAudit] = useState<AuditEvent[] | null>(null)
  const [auditDown, setAuditDown] = useState(false)
  const [approvingId, setApprovingId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [auditKey, setAuditKey] = useState(0)
  const stopStream = useRef<(() => void) | null>(null)
  const evidenceRef = useRef<HTMLDivElement>(null)

  useEffect(() => () => stopStream.current?.(), [])

  useEffect(() => {
    let stale = false
    getAudit(deal.id)
      .then((events) => {
        if (stale) return
        setAudit(Array.isArray(events) ? events : [])
        setAuditDown(false)
      })
      .catch(() => {
        if (!stale) setAuditDown(true)
      })
    return () => {
      stale = true
    }
  }, [deal.id, auditKey])

  const selected = deal.milestones.find((m) => m.id === selectedId)
  const verdictFor = (id: string) => deal.verdicts.find((v) => v.milestone_id === id)

  const proposals = fresh ?? proposalsFromAudit(audit ?? [])
  const paid = { ...paidFromAudit(audit ?? []), ...approved }
  const releasedUsd = Object.values(paid)
    .filter((p) => p.status === 'sent')
    .reduce((sum, p) => sum + p.amount_usd, 0)
  const awaitingUsd = (proposals ?? [])
    .filter((p) => p.gate.passed && !paid[p.proposal.milestone_id])
    .reduce((sum, p) => sum + p.proposal.amount_usd, 0)

  const checked = deal.verdicts.length > 0
  const stage: Stage = releasedUsd > 0 ? 4 : checked ? 2 : 0

  function trancheState(m: Milestone): TrancheState {
    if (paid[m.id]?.status === 'sent') return 'released'
    const item = proposals?.find((p) => p.proposal.milestone_id === m.id)
    if (item) return item.gate.passed ? 'ready' : 'blocked'
    return verdictFor(m.id)?.verdict ?? 'unchecked'
  }

  // Paid and proposed amounts come from the backend; otherwise the term sheet's share, for display.
  const trancheAmount = (m: Milestone) =>
    paid[m.id]?.amount_usd ??
    proposals?.find((p) => p.proposal.milestone_id === m.id)?.proposal.amount_usd ??
    shareAmount(deal, m)

  // Rings cleared, from the outside in: boundary and engine once a check has run, the gate once
  // a proposal has passed it, approval once something has been released.
  const ringsLit = !checked
    ? 0
    : releasedUsd > 0
      ? 4
      : (proposals ?? []).some((p) => p.gate.passed)
        ? 3
        : 2

  async function runCheck() {
    setNotice(null)
    setRun('running')
    setLaneEvents({})
    setSearchHits(null)
    try {
      await startInvestigation(deal.id)
    } catch (err) {
      setRun('idle')
      setNotice(friendly(err))
      return
    }
    stopStream.current?.()
    const onEvent = (e: AgentEvent) => {
      setLaneEvents((prev) => ({ ...prev, [e.lane]: e }))
      if (e.lane === 'investigator' && e.msg.startsWith('Search hits:')) setSearchHits(e)
    }
    stopStream.current = streamAgentEvents(deal.id, onEvent, async (completed) => {
      if (!completed) {
        setRun('idle')
        setNotice('The live update stopped before the check finished. Please run it again.')
        return
      }
      try {
        await onRefresh()
        setProposals(await proposePayouts(deal.id))
        setRun('done')
        setAuditKey((k) => k + 1)
      } catch (err) {
        setRun('idle')
        setNotice(friendly(err))
      }
    })
  }

  async function approve(proposalId: string) {
    setNotice(null)
    setApprovingId(proposalId)
    try {
      const payout = await approvePayout(proposalId, deal.investor.id)
      const milestoneId = proposals?.find((p) => p.proposal.id === proposalId)?.proposal.milestone_id
      if (milestoneId && payout.status === 'sent') setApproved((prev) => ({ ...prev, [milestoneId]: payout }))
      setAuditKey((k) => k + 1)
    } catch (err) {
      setNotice(friendly(err))
    } finally {
      setApprovingId(null)
    }
  }

  // One button for the whole flow: check, then approve, then the result.
  const waiting = (proposals ?? []).find((p) => p.gate.passed && !paid[p.proposal.milestone_id])
  const lockedUsd = deal.total_amount_usd - releasedUsd
  const next: NextStep =
    run === 'running'
      ? { label: 'Checking the record…', hint: 'AI agents are reading the official record. Code will decide.', busy: true }
      : waiting
        ? {
            label: `Approve ${usd(waiting.proposal.amount_usd)}`,
            hint: `Confirmed by the record. Press to release ${usd(waiting.proposal.amount_usd)} on the sandbox ledger.`,
            onClick: () => void approve(waiting.proposal.id),
            busy: approvingId !== null,
          }
        : releasedUsd > 0
          ? {
              label: `Released ${usd(releasedUsd)}`,
              hint: `Done. ${usd(lockedUsd)} stays locked because the record does not prove it.`,
            }
          : {
              label: checked ? 'Check again' : 'Check the record',
              hint: checked
                ? 'Press to check the record again and work out what can be released.'
                : 'Press the button. Money moves only if the official record proves the milestone.',
              onClick: () => void runCheck(),
            }

  function showEvidence(milestoneId: string) {
    setSelectedId(milestoneId)
    evidenceRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }

  return (
    <>
      <button className="back" onClick={onBack}>
        ← All deals
      </button>
      <h2 className="deal-title">{deal.title}</h2>
      <p className="quiet deal-parties">
        {deal.seller.name} · funded by {deal.investor.name} · payee{' '}
        <code>{deal.payee_account_id}</code>
      </p>

      <Integrity events={audit} />

      <Steps done={stage} running={run === 'running'} />

      <div className="money-split">
        <MoneyBar deal={deal} releasedUsd={releasedUsd} awaitingUsd={awaitingUsd}>
          <TrancheBar deal={deal} stateOf={trancheState} amountOf={trancheAmount} onSelect={showEvidence} />
        </MoneyBar>
        <Solar
          planets={deal.milestones.map((m) => ({
            id: m.id,
            name: m.description,
            amountUsd: trancheAmount(m),
            state: trancheState(m),
          }))}
          lit={ringsLit}
          live={run === 'running'}
          coreTop={usd(deal.total_amount_usd - releasedUsd)}
          coreBottom="locked in the vault"
          onPick={showEvidence}
          next={next}
        />
      </div>

      <section className="card run-card">
        <div className="run-line">
          <button className="primary big" onClick={runCheck} disabled={run === 'running'}>
            {run === 'running' ? 'Checking…' : checked ? 'Check again' : 'Check claims against the record'}
          </button>
          <p className="agent-line quiet">
            Agents search and quote the official record. They never decide a verdict or an amount.
          </p>
        </div>
        <AgentLanes events={laneEvents} searchHits={searchHits} running={run === 'running'} finished={run !== 'running' && checked} />
      </section>

      {notice && (
        <p className="notice" role="alert">
          {notice}
        </p>
      )}

      <div className="deal-columns">
        <section>
          <h2 className="eyebrow">Claims</h2>
          <ul className="claims">
            {deal.milestones.map((m) => (
              <li key={m.id}>
                <button
                  className={`claim card ${verdictFor(m.id)?.verdict ?? 'unchecked'}${m.id === selectedId ? ' selected' : ''}`}
                  aria-pressed={m.id === selectedId}
                  onClick={() => setSelectedId(m.id)}
                >
                  <span className="claim-head">
                    <strong>{m.description}</strong>
                    <VerdictBadge verdict={verdictFor(m.id)?.verdict} />
                  </span>
                  <span className="quiet">
                    {m.share_pct}% of funding · <span className="amount">{usd(shareAmount(deal, m))}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
        <div ref={evidenceRef}>
          {selected && <EvidencePanel deal={deal} milestone={selected} verdict={verdictFor(selected.id)} />}
        </div>
      </div>

      <PayoutPanel
        deal={deal}
        proposals={proposals}
        paid={paid}
        approvingId={approvingId}
        onApprove={approve}
        onShowEvidence={showEvidence}
      />

      <AuditTrail deal={deal} events={audit} unavailable={auditDown} />
    </>
  )
}
