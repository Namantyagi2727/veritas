import { VERDICT_LABEL } from '../format'
import type { Verdict } from '../types'

export function VerdictBadge({ verdict }: { verdict?: Verdict }) {
  if (!verdict) return <span className="badge pending">Not checked yet</span>
  return <span className={`badge ${verdict}`}>{VERDICT_LABEL[verdict]}</span>
}

// One dot per milestone for the deal list: filled and colored once it has a verdict.
export function VerdictDots({ verdicts, total }: { verdicts: Verdict[]; total: number }) {
  const counts = verdicts.reduce<Record<string, number>>((acc, v) => {
    acc[v] = (acc[v] ?? 0) + 1
    return acc
  }, {})
  const summary =
    verdicts.length === 0
      ? 'not checked yet'
      : Object.entries(counts)
          .map(([v, n]) => `${n} ${VERDICT_LABEL[v as Verdict].toLowerCase()}`)
          .join(', ')
  return (
    <span className="dots" role="img" aria-label={`Claims: ${summary}`} title={summary}>
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={`dot ${verdicts[i] ?? 'pending'}`} />
      ))}
    </span>
  )
}
