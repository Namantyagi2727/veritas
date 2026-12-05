import type { SourceKind, Verdict } from './types'

const usdFormat = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
})

export const usd = (amount: number) => usdFormat.format(amount)

export const VERDICT_LABEL: Record<Verdict, string> = {
  confirmed: 'Confirmed',
  unproven: 'Unproven',
  contradicted: 'Contradicted by record',
}

export const SOURCE_LABEL: Record<SourceKind, string> = {
  official_registry: 'Official registry',
  regulator: 'Regulator',
  company_pr: 'Company press release',
  secondary: 'Secondary source',
}

// Display only. Which sources count as proof is decided by policy/terms.json in the backend.
export const isOfficial = (kind: SourceKind) => kind === 'official_registry' || kind === 'regulator'
