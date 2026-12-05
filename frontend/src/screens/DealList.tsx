import { VerdictDots } from '../components/VerdictBadge'
import { Solar } from '../components/Solar'
import { usd } from '../format'
import type { DealView } from '../types'

export function DealList({ deals, onOpen }: { deals: DealView[]; onOpen: (id: string) => void }) {
  if (deals.length === 0) return <p className="quiet">No deals are listed yet.</p>
  return (
    <section>
      <div className="hero">
        <Solar
          planets={deals.flatMap((d) =>
            d.milestones.map((m) => ({
              id: `${d.id}/${m.id}`,
              name: m.description,
              amountUsd: (d.total_amount_usd * m.share_pct) / 100,
              state: d.verdicts.find((v) => v.milestone_id === m.id)?.verdict ?? ('unchecked' as const),
            })),
          )}
          lit={deals.some((d) => d.verdicts.length > 0) ? 2 : 0}
          live={false}
          coreTop={usd(deals.reduce((sum, d) => sum + d.total_amount_usd, 0))}
          coreBottom="held"
          onPick={(id) => onOpen(id.split('/')[0])}
        />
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
