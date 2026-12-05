import { VerdictDots } from '../components/VerdictBadge'
import { usd } from '../format'
import type { DealView } from '../types'

const LAYERS = ['Boundary', 'Engine', 'Gate', 'Approval']

export function DealList({ deals, onOpen }: { deals: DealView[]; onOpen: (id: string) => void }) {
  if (deals.length === 0) return <p className="quiet">No deals are listed yet.</p>
  return (
    <section>
      <div className="hero">
        {/* The vault and the four layers a payout has to pass, the same four the attack screen shows. */}
        <svg className="orbit" viewBox="0 0 560 560" role="img" aria-label="Funds held behind four layers: boundary, engine, gate, approval">
          {LAYERS.map((name, i) => {
            const r = 250 - i * 52
            return (
              <g key={name}>
                <circle className="orbit-ring" cx="280" cy="280" r={r} />
                <g className={`orbit-spin s${i}`}>
                  <circle className="orbit-node" cx="280" cy={280 - r} r="4" />
                </g>
                <text className="orbit-label" x="280" y={280 - r + 18} textAnchor="middle">
                  {name}
                </text>
              </g>
            )
          })}
          <circle className="orbit-core" cx="280" cy="280" r="62" />
          <path className="orbit-lock" d="M268 276v-8a12 12 0 0 1 24 0v8m-30 0h36v24h-36z" />
          <text className="orbit-held" x="280" y="322" textAnchor="middle">
            {usd(deals.reduce((sum, d) => sum + d.total_amount_usd, 0))} held
          </text>
        </svg>
        <p className="eyebrow">Staged funding · verified</p>
        <h1>
          Funding moves when the record <em>proves it.</em>
        </h1>
        <p className="lede">
          Veritas holds an investor's staged funding and releases each tranche only when the milestone is proven
          from the official record.
        </p>
        <ol className="principles">
          <li>
            <strong>AI investigates</strong>
            <span>Agents read the sources and return exact quotes.</span>
          </li>
          <li>
            <strong>Code decides the money</strong>
            <span>Verdicts and amounts come from the term sheet, never from a model.</span>
          </li>
          <li>
            <strong>The investor approves</strong>
            <span>Nothing is paid without a person's sign-off.</span>
          </li>
        </ol>
      </div>
      <h2 className="eyebrow">Deals</h2>
      <ul className="deal-rows">
        {deals.map((deal) => (
          <li key={deal.id}>
            <button className="deal-row card" onClick={() => onOpen(deal.id)}>
              <span className="deal-row-main">
                <strong>{deal.title}</strong>
                <span className="quiet">{deal.seller.name}</span>
              </span>
              <VerdictDots
                total={deal.milestones.length}
                verdicts={deal.milestones.flatMap((m) => {
                  const v = deal.verdicts.find((x) => x.milestone_id === m.id)
                  return v ? [v.verdict] : []
                })}
              />
              <span className="amount">{usd(deal.total_amount_usd)}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
