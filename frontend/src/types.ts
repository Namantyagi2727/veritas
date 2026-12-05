// Data shapes from docs/CONTRACT.md (owner: Naman). Keep in sync with that file.

export type Party = { id: string; name: string }

export type DealStatus = 'draft' | 'investigating' | 'listed' | 'funded'

export type Milestone = {
  id: string
  description: string
  claim_text: string
  share_pct: number
}

export type Deal = {
  id: string
  title: string
  seller: Party
  investor: Party
  total_amount_usd: number
  payee_account_id: string
  milestones: Milestone[]
  status: DealStatus
}

export type FactStatus = 'met' | 'not_met' | 'unknown'
export type SourceKind = 'official_registry' | 'regulator' | 'company_pr' | 'secondary'

export type Fact = {
  deal_id: string
  milestone_id: string
  status: FactStatus
  quote: string
  source_url: string
  source_kind: SourceKind
  extractor: 'A' | 'B' | 'skeptic'
  fetched_at: string
}

export type Verdict = 'confirmed' | 'unproven' | 'contradicted'

export type ClaimVerdict = {
  milestone_id: string
  verdict: Verdict
  facts: Fact[]
  reason_code: string
}

// GET /deals and GET /deals/{id} return this ([] verdicts before investigation).
export type DealView = Deal & { verdicts: ClaimVerdict[] }

export type PayoutProposal = {
  id: string
  deal_id: string
  milestone_id: string
  amount_usd: number
  payee_account_id: string
  computed_by: string
}

export type GateCheck = {
  name: 'amount_matches_engine' | 'payee_on_file' | 'under_cap' | 'kill_switch_off'
  passed: boolean
  detail: string
}

export type GateResult = { proposal_id: string; passed: boolean; checks: GateCheck[] }

// One item of POST /deals/{id}/payouts/propose.
export type ProposalWithGate = { proposal: PayoutProposal; gate: GateResult }

export type Payout = {
  id: string
  proposal_id: string
  amount_usd: number
  payee_account_id: string
  ledger: 'sandbox'
  status: 'sent' | 'blocked'
  approved_by: string
}

// Append-only audit log. `step` is one of the nine flow steps in docs/CONTRACT.md.
export type AuditEvent = {
  id: string
  ts: string
  deal_id: string
  step: number
  actor: string
  type: string
  payload: Record<string, unknown>
}

// POST /deals/{id}/replay (stretch): the payout code re-run on the stored evidence.
export type ReplayResult = {
  deal_id: string
  evidence: { store: 'archil' | 'local'; disk_id: string; sha256: string }
  proposals: PayoutProposal[]
  matches_original: boolean
}

export type AgentLane = 'investigator' | 'extractor_a' | 'extractor_b' | 'skeptic' | 'gate' | 'payout'

export type AgentEvent = {
  ts: string
  deal_id: string
  lane: AgentLane
  level: 'info' | 'warn' | 'block'
  msg: string
}
