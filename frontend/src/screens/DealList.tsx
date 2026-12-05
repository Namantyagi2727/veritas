import { VerdictDots } from '../components/VerdictBadge'
import { usd } from '../format'
import type { DealView } from '../types'

export function DealList({ deals, onOpen }: { deals: DealView[]; onOpen: (id: string) => void }) {
  if (deals.length === 0) return <p className="quiet">No deals are listed yet.</p>
  return (
    <section>
      <h2 className="eyebrow">Verified deals</h2>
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
