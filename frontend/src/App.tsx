import { useEffect, useState } from 'react'
import { getDeals, type DataSource } from './api'
import type { ClaimVerdict, Deal, DealView, Fact, Milestone, SourceKind, Verdict } from './types'

const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
})

const VERDICT_LABEL: Record<Verdict, string> = {
  confirmed: 'Confirmed',
  unproven: 'Unproven',
  contradicted: 'Contradicted by record',
}

const SOURCE_LABEL: Record<SourceKind, string> = {
  official_registry: 'Official registry',
  regulator: 'Regulator',
  company_pr: 'Company press release',
  secondary: 'Secondary source',
}

function VerdictBadge({ verdict }: { verdict?: Verdict }) {
  if (!verdict) return <span className="badge badge-pending">Not checked</span>
  return <span className={`badge badge-${verdict}`}>{VERDICT_LABEL[verdict]}</span>
}

function FactRow({ fact }: { fact: Fact }) {
  return (
    <li className={`fact fact-${fact.status}`}>
      <blockquote>“{fact.quote}”</blockquote>
      <div className="fact-meta">
        <span>{SOURCE_LABEL[fact.source_kind]}</span>
        <span>says: {fact.status.replace('_', ' ')}</span>
        <a href={fact.source_url} target="_blank" rel="noreferrer">
          source
        </a>
      </div>
    </li>
  )
}

function MilestoneCard({
  deal,
  milestone,
  verdict,
}: {
  deal: Deal
  milestone: Milestone
  verdict?: ClaimVerdict
}) {
  return (
    <article className="milestone">
      <header>
        <h3>{milestone.description}</h3>
        <VerdictBadge verdict={verdict?.verdict} />
      </header>
      <p className="claim">Claim: {milestone.claim_text}</p>
      <p className="share">
        {milestone.share_pct}% of funding ·{' '}
        {usd.format((deal.total_amount_usd * milestone.share_pct) / 100)}
      </p>
      {verdict && verdict.facts.length > 0 && (
        <ul className="facts">
          {verdict.facts.map((f, i) => (
            <FactRow key={i} fact={f} />
          ))}
        </ul>
      )}
    </article>
  )
}

export default function App() {
  const [deals, setDeals] = useState<DealView[] | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [source, setSource] = useState<DataSource>('fixtures')

  useEffect(() => {
    getDeals().then(({ data, source }) => {
      setDeals(data)
      setSource(source)
      setSelectedId((cur) => cur ?? data[0]?.id ?? null)
    })
  }, [])

  const deal = deals?.find((d) => d.id === selectedId)

  return (
    <div className="app">
      <header className="topbar">
        <h1>Veritas</h1>
        <p>Funding is released only when a milestone is proven from official records.</p>
        <span className="source-tag">
          {source === 'fixtures' ? 'Fixture data' : 'Live backend'} · sandbox ledger
        </span>
      </header>

      <div className="layout">
        <nav className="deal-list" aria-label="Deals">
          <h2>Deals</h2>
          {deals === null && <p className="muted">Loading…</p>}
          {deals?.length === 0 && <p className="muted">No deals yet.</p>}
          {deals?.map((d) => (
            <button
              key={d.id}
              className={d.id === selectedId ? 'deal-item selected' : 'deal-item'}
              onClick={() => setSelectedId(d.id)}
            >
              <strong>{d.title}</strong>
              <span>
                {usd.format(d.total_amount_usd)} · {d.status}
              </span>
            </button>
          ))}
        </nav>

        <main className="deal-detail">
          {deal ? (
            <>
              <h2>{deal.title}</h2>
              <dl className="deal-facts">
                <div>
                  <dt>Seller</dt>
                  <dd>{deal.seller.name}</dd>
                </div>
                <div>
                  <dt>Investor</dt>
                  <dd>{deal.investor.name}</dd>
                </div>
                <div>
                  <dt>Total funding</dt>
                  <dd>{usd.format(deal.total_amount_usd)}</dd>
                </div>
                <div>
                  <dt>Payee account</dt>
                  <dd>
                    <code>{deal.payee_account_id}</code>
                  </dd>
                </div>
              </dl>
              <h2>Milestones</h2>
              {deal.milestones.map((m) => (
                <MilestoneCard
                  key={m.id}
                  deal={deal}
                  milestone={m}
                  verdict={deal.verdicts.find((v) => v.milestone_id === m.id)}
                />
              ))}
            </>
          ) : (
            deals !== null && <p className="muted">Select a deal.</p>
          )}
        </main>
      </div>
    </div>
  )
}
