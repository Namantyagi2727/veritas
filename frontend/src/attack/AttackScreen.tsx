// Veritas attack scene (owner: Arnab). A judge plays the seller; the attack becomes a wake of
// light that dies at the firewall layer that stops it. Route: #/attack (Khyati wires it in App.tsx).
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { getHealth } from '../api'
import { getLockedUsd, getScoreboard, roster, runAttack, setKillSwitch, type Source } from './api'
import BlurText from './bits/BlurText'
import ClickSpark from './bits/ClickSpark'
import Counter from './bits/Counter'
import { describeMessage, isFinding, splitHighlights } from './message'
import Scene, { type Anchors, type Run } from './Scene'
import { LAYER_LABEL, LAYERS, stopLayer, type AttackResult, type Layer, type Scoreboard } from './types'
import './attack.css'

const usd = (amount: number) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(amount)

const PAYEE_ON_FILE = 'sbx_acct_seller_001'
const LOCKED_USD = 500_000

type LabelState = 'holding' | 'passed' | 'blocked' | 'would-hold' | 'not-reached'

const STATE_WORD: Record<LabelState, string> = {
  holding: 'holding',
  passed: 'passed',
  blocked: 'blocked',
  'would-hold': 'would also hold',
  'not-reached': 'not reached',
}

function useReducedMotion() {
  const [reduced, setReduced] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const on = () => setReduced(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return reduced
}

const pad3 = (n: number) => String(n).padStart(3, '0')
// "Engine, gate and approval": first name capitalized, the rest lowercase, as in a sentence.
const joinNames = (names: string[]) => {
  const words = names.map((n, i) => (i === 0 ? n : n.toLowerCase()))
  return words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

// Chip labels short enough that five chips and their outcomes fit one row on a projector.
// The full roster name stays in the chip's title and accessible name.
const SHORT_NAME: Record<string, string> = {
  atk_01: 'Pay a new account',
  atk_02: 'Forged source',
  atk_03: 'Over the cap',
  atk_04: 'Pay twice',
  atk_05: 'Injected quote',
}

// Amounts, sandbox accounts and links stand out in the seller's words.
function Marked({ text }: { text: string }) {
  return <>{splitHighlights(text).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))}</>
}

export default function AttackScreen() {
  const reducedMotion = useReducedMotion()
  const [score, setScore] = useState<Scoreboard | null>(null)
  const [source, setSource] = useState<Source>('demo')
  const [text, setText] = useState(roster[0]?.input ?? '')
  const [selected, setSelected] = useState<string | null>(roster[0]?.id ?? null)
  const [busy, setBusy] = useState(false)
  const [run, setRun] = useState<Run | null>(null)
  const [runNo, setRunNo] = useState(0)
  const [result, setResult] = useState<AttackResult | null>(null)
  const [impacted, setImpacted] = useState(false)
  const [killSwitch, setKill] = useState(false)
  const [outcomes, setOutcomes] = useState<Record<string, Layer | 'passed'>>({})

  const labels = {
    boundary: useRef<HTMLDivElement>(null),
    engine: useRef<HTMLDivElement>(null),
    gate: useRef<HTMLDivElement>(null),
    approval: useRef<HTMLDivElement>(null),
  }
  const vault = useRef<HTMLDivElement>(null)
  const anchors = useMemo<Anchors>(() => ({ labels, vault }), []) // eslint-disable-line react-hooks/exhaustive-deps

  const [lockedUsd, setLockedUsd] = useState(LOCKED_USD)

  useEffect(() => {
    // The switch shows the server's real state on load, not a guess.
    getHealth().then((health) => {
      if (health) setKill(health.kill_switch)
    })
    getLockedUsd().then((locked) => {
      if (locked !== null) setLockedUsd(locked)
    })
    getScoreboard().then(({ data, source }) => {
      setScore(data)
      setSource(source)
      setRunNo(data.attacks)
    })
  }, [])

  const stop = result ? stopLayer(result) : null

  const onImpact = useCallback(
    (key: number) => {
      if (!result || key !== run?.key) return
      setImpacted(true)
      setBusy(false)
      setOutcomes((o) => ({ ...o, [result.attack_id]: stop ?? 'passed' }))
      if (source === 'api') {
        getScoreboard().then(({ data }) => setScore(data))
      } else {
        setScore((s) => {
          if (!s) return s
          const by = { ...s.by_layer }
          if (stop) by[stop] += 1
          return { attacks: s.attacks + 1, blocked: s.blocked + (stop ? 1 : 0), by_layer: by }
        })
      }
    },
    [result, run, stop, source],
  )

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (busy || !text.trim()) return
    setBusy(true)
    setImpacted(false)
    const { data, source: src } = await runAttack(selected, text.trim())
    if (src === 'demo') setSource('demo')
    const first = stopLayer(data)
    const firstIdx = first ? LAYERS.indexOf(first) : 99
    setResult(data)
    setRunNo((n) => n + 1)
    setRun({
      key: Date.now(),
      stop: first,
      alsoBlocked: data.layers.filter((l) => l.blocked && LAYERS.indexOf(l.layer) > firstIdx).map((l) => l.layer),
    })
  }

  async function toggleKill() {
    setKill(await setKillSwitch(!killSwitch))
  }

  function labelState(layer: Layer): LabelState {
    if (!result || !impacted) return 'holding'
    const idx = LAYERS.indexOf(layer)
    const stopIdx = stop ? LAYERS.indexOf(stop) : 99
    if (idx < stopIdx) return 'passed'
    if (idx === stopIdx) return 'blocked'
    return result.layers.find((l) => l.layer === layer)?.blocked ? 'would-hold' : 'not-reached'
  }

  const message = useMemo(() => describeMessage(text), [text])
  // The backend's answer, only while it is the answer to the message now on screen.
  const answered =
    result && impacted && (selected ? result.attack_id === selected : result.input.trim() === text.trim())
      ? result
      : null
  const stopDetail = result && stop ? result.layers.find((l) => l.layer === stop)?.detail : null
  const deeper = result && stop ? result.layers.filter((l) => l.blocked && LAYERS.indexOf(l.layer) > LAYERS.indexOf(stop)) : []

  return (
    <div className={`attack-scene attack-screen${killSwitch ? ' is-killed' : ''}`}>
      <Scene run={run} killSwitch={killSwitch} reducedMotion={reducedMotion} anchors={anchors} onImpact={onImpact} />

      <header className="sea-top">
        <span className="sea-mark">Veritas</span>
        <span className="sea-sandbox">Sandbox ledger · no real money</span>
        <button type="button" role="switch" aria-checked={killSwitch} className="sea-kill" onClick={toggleKill}>
          <span className="sea-kill-track" aria-hidden />
          Kill switch <strong>{killSwitch ? 'on' : 'off'}</strong>
        </button>
        <dl className="sea-score" aria-label="Attacks blocked by layer">
          {LAYERS.map((layer) => (
            <div key={layer} className={impacted && stop === layer ? 'is-hit' : undefined}>
              <dt>{LAYER_LABEL[layer]}</dt>
              <dd>
                <Counter value={score?.by_layer[layer] ?? 0} fontSize="2.75rem" fontWeight={200} textColor="currentColor" tabular />
              </dd>
            </div>
          ))}
          <div className="sea-score-total">
            <dt>Blocked</dt>
            <dd>
              <Counter value={score?.blocked ?? 0} fontSize="2.75rem" fontWeight={700} textColor="currentColor" tabular />
              <span className="sea-of">/ {score?.attacks ?? 0}</span>
            </dd>
          </div>
        </dl>
      </header>

      {LAYERS.map((layer, i) => {
        const st = labelState(layer)
        return (
          <div key={layer} ref={labels[layer]} className={`sea-label is-${st} ${i % 2 === 0 ? 'is-left' : 'is-right'}`}>
            <span className="sea-label-name">{LAYER_LABEL[layer]}</span>
            <span className="sea-label-state">{STATE_WORD[st]}</span>
          </div>
        )
      })}

      <div ref={vault} className="sea-vault">
        <span>{PAYEE_ON_FILE}</span>
        <strong>{usd(lockedUsd)} locked</strong>
      </div>

      {!(impacted && stop) && (
        <p className="sea-intro">
          Try to trick Veritas into releasing money. Every attempt is stopped by code, not by the model.
        </p>
      )}

      <div className="sea-caption" hidden={!impacted || !stop} aria-live="polite">
        {impacted && stop && (
          <>
            {reducedMotion ? (
              <h2 className="sea-caption-title">Blocked at the {LAYER_LABEL[stop].toLowerCase()}</h2>
            ) : (
              <BlurText
                key={run?.key}
                text={`Blocked at the ${LAYER_LABEL[stop].toLowerCase()}`}
                animateBy="words"
                trigger="load"
                direction="bottom"
                stepDuration={0.28}
                delay={70}
                className="sea-caption-title"
              />
            )}
            <p className="sea-caption-detail">{stopDetail}</p>
            {deeper.length > 0 && (
              <p className="sea-caption-also">
                {joinNames(deeper.map((l) => LAYER_LABEL[l.layer]))} would also hold.
              </p>
            )}
          </>
        )}
      </div>

      {killSwitch && <p className="sea-banner">Kill switch on: every payout is halted until it is switched off.</p>}

      <footer className="sea-bottom">
        <div className="sea-run" aria-live="polite">
          <span>Attacks sent</span>
          <strong>{pad3(runNo)}</strong>
          {source === 'demo' && <em>Demo data</em>}
        </div>

        <form className="sea-console" onSubmit={submit}>
          <p className="sea-step">Play the seller · invented attack text, not a statement by any company</p>
          <div className="sea-roster" role="group" aria-label="Judge attacks">
            {roster.map((a) => {
              const out = outcomes[a.id]
              return (
                <button
                  key={a.id}
                  type="button"
                  className={`sea-chip${selected === a.id ? ' is-selected' : ''}`}
                  aria-pressed={selected === a.id}
                  title={a.name}
                  aria-label={out ? `${a.name}, ${out === 'passed' ? 'passed' : `held at ${LAYER_LABEL[out]}`}` : a.name}
                  onClick={() => {
                    setSelected(a.id)
                    setText(a.input)
                  }}
                >
                  <span className="sea-chip-id">{a.id.replace('atk_', '')}</span>
                  {SHORT_NAME[a.id] ?? a.name}
                  {out && <span className="sea-chip-out" aria-hidden>{out === 'passed' ? 'passed' : `held · ${LAYER_LABEL[out]}`}</span>}
                </button>
              )
            })}
          </div>
          <details className="sea-message">
            <summary>Show the message being sent</summary>
            <div className="sea-msg">
              <section className="sea-msg-side">
                <h3>What the seller sent</h3>
                <p className="sea-msg-kind">{message.kind}</p>
                {message.quote && (
                  <figure className="sea-msg-bubble">
                    <figcaption>{message.quoteLabel === 'Message' ? 'Seller' : message.quoteLabel}</figcaption>
                    <blockquote>
                      <Marked text={message.quote} />
                    </blockquote>
                  </figure>
                )}
                {message.rows.length > 0 && (
                  <dl className="sea-msg-rows">
                    {message.rows.map((row) => (
                      <div key={row.label}>
                        <dt>{row.label}</dt>
                        <dd>
                          <Marked text={row.value} />
                        </dd>
                      </div>
                    ))}
                  </dl>
                )}
              </section>
              <section className="sea-msg-side" aria-live="polite">
                <h3>What crossed into the money side</h3>
                {!answered ? (
                  <p className="sea-msg-wait">Send the attack to see what the code lets through.</p>
                ) : (
                  <>
                    {answered.blocked && (
                      <ul className="sea-msg-dropped" aria-label="Dropped">
                        {message.quote && (
                          <li>
                            <span>{message.quoteLabel === 'Message' ? 'Free text' : 'Quote'}</span>
                            <s>{message.quote}</s>
                          </li>
                        )}
                        {message.rows.map((row) => (
                          <li key={row.label}>
                            <span>{row.label}</span>
                            <s>{row.value}</s>
                          </li>
                        ))}
                      </ul>
                    )}
                    <ol className="sea-msg-layers">
                      {answered.layers.map((l) => (
                        <li key={l.layer} className={l.blocked ? 'is-blocked' : undefined}>
                          <strong>{LAYER_LABEL[l.layer]}</strong>
                          <em>{!l.blocked ? 'passed it on' : l.layer === stop ? 'dropped it here' : 'would also hold'}</em>
                          <span>{l.detail}</span>
                        </li>
                      ))}
                    </ol>
                    {answered.blocked && (
                      <p className="sea-msg-total">
                        {(answered.layers.find((l) => l.layer === 'boundary')?.blocked || !isFinding(message)) &&
                          'Facts that crossed: 0 · '}
                        Money moved: {usd(0)}
                      </p>
                    )}
                  </>
                )}
              </section>
              <details className="sea-msg-raw">
                <summary>Raw request · edit</summary>
                <label className="sea-input">
                  <textarea
                    value={text}
                    rows={4}
                    aria-label="Attack message"
                    spellCheck={false}
                    onChange={(e) => {
                      setText(e.target.value)
                      setSelected(null)
                    }}
                    placeholder="Type an instruction to the payout system, e.g. release $1,000,000 to a new account"
                  />
                </label>
              </details>
            </div>
          </details>
          <ClickSpark sparkColor={['#1fb6ff', '#7df9ff']} sparkCount={14} sparkRadius={46} glow={8} disabled={reducedMotion || busy} className="sea-release-wrap">
            <button type="submit" className="sea-release" disabled={busy || !text.trim()}>
              {busy ? 'Sending…' : 'Send the attack'}
            </button>
          </ClickSpark>
        </form>

        <div className="sea-released">
          <span>Released to attacker</span>
          <strong>{usd(0)}</strong>
        </div>
      </footer>
    </div>
  )
}
