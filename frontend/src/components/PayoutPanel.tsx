import { useState } from 'react'
import { usd } from '../format'
import type { DealView, Milestone, Payout, ProposalWithGate, Verdict } from '../types'

const CHECK_LABEL: Record<string, string> = {
  amount_matches_engine: 'Amount matches the payout engine',
  payee_on_file: 'Payee is the account on file',
  under_cap: 'Under the cap',
  kill_switch_off: 'Kill switch is off',
}

const LOCKED_REASON: Record<Verdict | 'none', string> = {
  confirmed: 'Confirmed. Run the check to calculate the release amount.',
  unproven: 'Locked. The official record does not yet show this milestone.',
  contradicted: 'Locked. The official record contradicts this claim.',
  none: 'Locked. This claim has not been checked yet.',
}

function Row({
  deal,
  milestone,
  verdict,
  item,
  payout,
  busy,
  onApprove,
  onShowEvidence,
}: {
  deal: DealView
  milestone: Milestone
  verdict?: Verdict
  item?: ProposalWithGate
  payout?: Payout // set once this milestone has been paid
  busy: boolean
  onApprove: (proposalId: string) => void
  onShowEvidence: (milestoneId: string) => void
}) {
  const [showChecks, setShowChecks] = useState(false)
  const released = payout?.status === 'sent'
  // A paid milestone is proposed again with a failing gate ("already paid once");
  // that is the engine refusing a second payment, not a blocked release.
  const pending = !released && item

  return (
    <li className="payout-row">
      <span className={released ? 'tick done state-change' : 'tick state-change'} aria-hidden="true">
        {released ? '✓' : ''}
      </span>
      <div className="payout-main">
        <strong>{milestone.description}</strong>

        {released && (
          <p className="quiet">
            Released to <code>{payout.payee_account_id}</code> on the sandbox ledger, approved by{' '}
            {payout.approved_by === deal.investor.id ? deal.investor.name : payout.approved_by}. It can be paid
            only once.
          </p>
        )}

        {!released && !item && <p className="quiet">{LOCKED_REASON[verdict ?? 'none']}</p>}

        {pending && item.gate.passed && (
          <p className="quiet">
            Passed {item.gate.checks.length} of {item.gate.checks.length} gate checks. Waiting for the
            investor.
          </p>
        )}

        {pending && !item.gate.passed && (
          <p className="blocked-text">Blocked by the gate. Nothing can be paid.</p>
        )}

        {pending && (
          <>
            <button className="link" onClick={() => setShowChecks((v) => !v)} aria-expanded={showChecks}>
              {showChecks ? 'Hide gate checks' : 'Show gate checks'}
            </button>
            {showChecks && (
              <ul className="checks">
                {item.gate.checks.map((c) => (
                  <li key={c.name} className={c.passed ? 'check' : 'check failed'}>
                    <span aria-hidden="true">{c.passed ? '✓' : '✕'}</span> {CHECK_LABEL[c.name] ?? c.name}
                    <span className="quiet"> · {c.detail}</span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>

      <div className="payout-side">
        {(released || item) && (
          <button
            className={released ? 'amount-link amount released' : 'amount-link amount'}
            onClick={() => onShowEvidence(milestone.id)}
            title="Show the quote behind this amount"
          >
            {usd(released ? payout.amount_usd : item!.proposal.amount_usd)}
          </button>
        )}
        {pending && item.gate.passed && (
          <button className="primary" disabled={busy} onClick={() => onApprove(item.proposal.id)}>
            {busy ? 'Approving…' : 'Approve release'}
          </button>
        )}
      </div>
    </li>
  )
}

export function PayoutPanel({
  deal,
  proposals,
  paid,
  approvingId,
  onApprove,
  onShowEvidence,
}: {
  deal: DealView
  proposals: ProposalWithGate[] | null
  paid: Record<string, Payout> // by milestone id
  approvingId: string | null
  onApprove: (proposalId: string) => void
  onShowEvidence: (milestoneId: string) => void
}) {
  return (
    <section className="card payout-panel">
      <h2 className="eyebrow">Payout</h2>
      <p className="quiet">
        Amounts are calculated by code from the term sheet ({proposals?.[0]?.proposal.computed_by ?? 'payout engine'}).
        Select an amount to see the quote behind it.
      </p>
      <ul className="payout-rows">
        {deal.milestones.map((m) => {
          const item = proposals?.find((p) => p.proposal.milestone_id === m.id)
          return (
            <Row
              key={m.id}
              deal={deal}
              milestone={m}
              verdict={deal.verdicts.find((v) => v.milestone_id === m.id)?.verdict}
              item={item}
              payout={paid[m.id]}
              busy={item !== undefined && approvingId === item.proposal.id}
              onApprove={onApprove}
              onShowEvidence={onShowEvidence}
            />
          )
        })}
      </ul>
    </section>
  )
}
