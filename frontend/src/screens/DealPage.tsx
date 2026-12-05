import { useState } from 'react'
import { VerdictBadge } from '../components/VerdictBadge'
import { SOURCE_LABEL, isOfficial, usd } from '../format'
import type { ClaimVerdict, DealView, Fact, Milestone } from '../types'

// Display of the term sheet's share. The amount actually paid always comes from the
// backend's payout engine (PayoutProposal / Payout), never from this number.
const shareAmount = (deal: DealView, m: Milestone) => (deal.total_amount_usd * m.share_pct) / 100

function MoneyBar({ deal, releasedUsd }: { deal: DealView; releasedUsd: number }) {
  const provenUsd = deal.milestones
    .filter((m) => deal.verdicts.some((v) => v.milestone_id === m.id && v.verdict === 'confirmed'))
    .reduce((sum, m) => sum + shareAmount(deal, m), 0)
  const awaitingUsd = Math.max(provenUsd - releasedUsd, 0)
  return (
    <section className="money-bar card" aria-label="Funding status">
      <p className="money-line">
        <span className="money released state-change">{usd(releasedUsd)}</span>
        <span className="money-word"> released</span>
        <span className="money-sep"> · </span>
        <span className="money locked state-change">{usd(deal.total_amount_usd - releasedUsd)}</span>
        <span className="money-word"> locked</span>
      </p>
      <p className="quiet">
        {awaitingUsd > 0
          ? `${usd(awaitingUsd)} is proven from the official record and waits for the investor's approval.`
          : 'Funding is released only when a milestone is proven from the official record.'}{' '}
        Sandbox ledger, no real money.
      </p>
    </section>
  )
}

function Evidence({ fact }: { fact: Fact }) {
  return (
    <li className="evidence">
      <blockquote className="quote">{fact.quote}</blockquote>
      <p className="evidence-meta">
        <span className={isOfficial(fact.source_kind) ? 'kind official' : 'kind'}>
          {SOURCE_LABEL[fact.source_kind]}
        </span>
        <span>says the milestone is {fact.status.replace('_', ' ')}</span>
        <a href={fact.source_url} target="_blank" rel="noreferrer">
          Open source
        </a>
      </p>
    </li>
  )
}

function EvidencePanel({ milestone, verdict }: { milestone: Milestone; verdict?: ClaimVerdict }) {
  return (
    <section className="card evidence-panel" aria-live="polite">
      <h2 className="eyebrow">Evidence</h2>
      <p className="claim-text">{milestone.claim_text}</p>
      <VerdictBadge verdict={verdict?.verdict} />
      {!verdict || verdict.facts.length === 0 ? (
        <p className="quiet">No evidence has been collected for this claim yet.</p>
      ) : (
        <ul className="evidence-list">
          {verdict.facts.map((fact, i) => (
            <Evidence key={i} fact={fact} />
          ))}
        </ul>
      )}
    </section>
  )
}

export function DealPage({ deal, onBack }: { deal: DealView; onBack: () => void }) {
  const [selectedId, setSelectedId] = useState(deal.milestones[0]?.id)
  const selected = deal.milestones.find((m) => m.id === selectedId)
  const verdictFor = (id: string) => deal.verdicts.find((v) => v.milestone_id === id)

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

      {/* Released stays $0 until Stage 2 wires in payouts from the backend. */}
      <MoneyBar deal={deal} releasedUsd={0} />

      <div className="deal-columns">
        <section>
          <h2 className="eyebrow">Claims</h2>
          <ul className="claims">
            {deal.milestones.map((m) => (
              <li key={m.id}>
                <button
                  className={m.id === selectedId ? 'claim card selected' : 'claim card'}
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
        {selected && <EvidencePanel milestone={selected} verdict={verdictFor(selected.id)} />}
      </div>
    </>
  )
}
