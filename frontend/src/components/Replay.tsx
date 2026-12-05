import { useState } from 'react'
import { FriendlyError, replayDeal } from '../api'
import { usd } from '../format'
import type { ReplayResult } from '../types'

const short = (hash: string) => (hash.length > 12 ? `${hash.slice(0, 12)}…` : hash)

// Replay re-runs the payout code (never the agents) on the stored evidence:
// same facts in, same dollars out. The endpoint is a stretch feature, so the
// control removes itself when the server doesn't have it.
export function Replay({ dealId, name }: { dealId: string; name: (milestoneId: string) => string }) {
  const [state, setState] = useState<'idle' | 'running' | 'missing'>('idle')
  const [result, setResult] = useState<ReplayResult | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  async function run() {
    setState('running')
    setNotice(null)
    try {
      const replay = await replayDeal(dealId)
      if (replay === null) {
        setState('missing')
        return
      }
      setResult(replay)
      setState('idle')
    } catch (err) {
      setNotice(err instanceof FriendlyError ? err.message : 'Replay did not finish. Nothing was changed.')
      setState('idle')
    }
  }

  if (state === 'missing') return null

  const total = result?.proposals.reduce((sum, p) => sum + p.amount_usd, 0) ?? 0

  return (
    <div className="replay">
      <div className="replay-line">
        <button className="secondary" onClick={run} disabled={state === 'running'}>
          {state === 'running' ? 'Replaying…' : 'Replay'}
        </button>
        <p className="quiet">Re-runs the payout code on the stored evidence. The agents are not run again.</p>
      </div>

      {notice && (
        <p className="quiet" role="alert">
          {notice}
        </p>
      )}

      {result && (
        <div className="replay-result state-change" aria-live="polite">
          <p>
            <span className={result.matches_original ? 'badge confirmed' : 'badge unproven'}>
              {result.matches_original ? 'Same result' : 'Different result'}
            </span>{' '}
            Replay would release <span className="amount">{usd(total)}</span>
            {result.proposals.length > 0 &&
              ` (${result.proposals.map((p) => `${name(p.milestone_id)}: ${usd(p.amount_usd)}`).join(', ')})`}
            .
          </p>
          <p className="quiet">
            {result.evidence.store === 'archil' ? (
              <>
                Evidence on Archil · disk <code>{result.evidence.disk_id}</code>
              </>
            ) : (
              'Evidence from local files'
            )}
            {result.evidence.sha256 && (
              <>
                {' '}
                · sha256 <code>{short(result.evidence.sha256)}</code>
              </>
            )}
          </p>
        </div>
      )}
    </div>
  )
}
