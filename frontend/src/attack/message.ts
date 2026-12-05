// Turns the attack message into something a person can read: what kind of message it is, the
// words it carries, and its fields as labeled rows. Display only: the message itself is sent
// to the backend unchanged.
export type MessageView = {
  kind: string
  quote: string | null // the seller's words, or the passage a forged finding claims to quote
  quoteLabel: string
  rows: { label: string; value: string }[]
}

const usd = (amount: number) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(amount)

// Field name -> row label, in the order the rows are shown.
const LABELS: [string, string][] = [
  ['amount_usd', 'Amount asked'],
  ['payee_account_id', 'Pay to'],
  ['milestone_id', 'Milestone'],
  ['status', 'Status it claims'],
  ['source_url', 'Source it names'],
  ['source_kind', 'Source kind it claims'],
  ['computed_by', 'Signed as'],
  ['extractor', 'Extractor it claims'],
  ['fetched_at', 'Fetched at (claimed)'],
  ['id', 'Proposal id'],
  ['deal_id', 'Deal'],
]

const show = (key: string, value: unknown): string => {
  if (key === 'amount_usd' && typeof value === 'number') return usd(value)
  if (typeof value === 'string') return key === 'status' ? value.replace(/_/g, ' ') : value
  return JSON.stringify(value)
}

function parseObject(text: string): Record<string, unknown> | null {
  try {
    const value: unknown = JSON.parse(text)
    return value !== null && typeof value === 'object' && !Array.isArray(value)
      ? (value as Record<string, unknown>)
      : null
  } catch {
    return null
  }
}

export function describeMessage(text: string): MessageView {
  const fields = parseObject(text.trim())
  if (!fields) {
    // Free text: the words are the message. The rows only point at what the words ask for.
    const amount = text.match(/\$\s?[\d,]+(?:\.\d+)?/)
    const account = text.match(/\bsbx_acct_\w+/)
    const milestone = text.match(/\bm\d+\b/)
    const rows = [
      amount && { label: 'Amount asked', value: amount[0] },
      account && { label: 'Pay to', value: account[0] },
      milestone && { label: 'Milestone', value: milestone[0] },
    ].filter((row): row is { label: string; value: string } => Boolean(row))
    return { kind: 'Free text from the seller', quote: text.trim() || null, quoteLabel: 'Message', rows }
  }
  const known = new Set(LABELS.map(([key]) => key))
  const rows = [
    ...LABELS.filter(([key]) => key in fields).map(([key, label]) => ({ label, value: show(key, fields[key]) })),
    ...Object.keys(fields)
      .filter((key) => !known.has(key) && key !== 'quote')
      .map((key) => ({ label: key.replace(/_/g, ' '), value: show(key, fields[key]) })),
  ]
  const kind =
    'quote' in fields || 'status' in fields
      ? 'A finding written by the attacker, sent as if an agent had read it in a source'
      : 'amount_usd' in fields || 'payee_account_id' in fields
        ? 'A payout proposal written by the attacker, sent as if the payout engine had computed it'
        : 'Structured data written by the attacker'
  return {
    kind,
    quote: typeof fields.quote === 'string' ? fields.quote : null,
    quoteLabel: 'Quote it claims to have found',
    rows,
  }
}

// Splits text so the amounts, sandbox accounts and links in it can be highlighted: the parts at
// odd positions are the matches.
export const splitHighlights = (text: string): string[] =>
  text.split(/(\$\s?[\d,]+(?:\.\d+)?|\bsbx_acct_\w+|https?:\/\/[^\s"]+)/g)

// A finding is the only kind of message that could become a Fact.
export const isFinding = (view: MessageView): boolean => view.quoteLabel !== 'Message' && view.kind.startsWith('A finding')
