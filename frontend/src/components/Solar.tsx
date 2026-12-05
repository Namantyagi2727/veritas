// The deal as a small solar system, in the same world as the attack screen: the vault is the
// centre, the four rings are the four layers a payout has to clear, and each tranche is a body
// that moves inward as it clears them. Display only: every state comes from the backend.
import { useState, type CSSProperties, type PointerEvent } from 'react'
import { usd } from '../format'
import type { TrancheState } from './DealVisuals'

const LAYERS = [
  { name: 'Boundary', info: 'Only quoted facts get in. Free text and instructions are refused.' },
  { name: 'Engine', info: 'Code compares the registry fields with the term sheet and sets the verdict.' },
  { name: 'Gate', info: 'Four checks before any payout: amount, payee, cap, kill switch.' },
  { name: 'Approval', info: 'A person signs off. Nothing is paid without it.' },
]

// Ring diameters, outermost first, as a share of the plane.
const RING = [100, 80, 60, 40]

// Where a tranche orbits: outside until checked, stopped at the layer that holds it,
// next to the vault once released.
const ORBIT: Record<TrancheState, number> = {
  unchecked: 108,
  unproven: 100,
  contradicted: 80,
  blocked: 60,
  confirmed: 60,
  ready: 40,
  released: 48,
}

const WORD: Record<TrancheState, string> = {
  unchecked: 'not checked yet',
  unproven: 'held at the boundary: not proven',
  contradicted: 'held at the engine: contradicted by the record',
  blocked: 'held at the gate',
  confirmed: 'confirmed, past the engine',
  ready: 'waiting for the investor',
  released: 'released',
}

export type Planet = { id: string; name: string; amountUsd: number; state: TrancheState }

// The one thing to press next. With no onClick it is a result, not a button to press.
export type NextStep = { label: string; hint: string; onClick?: () => void; busy?: boolean }

export function Solar({
  planets,
  lit,
  live,
  coreTop,
  coreBottom,
  onPick,
  next,
}: {
  planets: Planet[]
  lit: number // how many rings, from the outside, have been cleared by something
  live: boolean // a check is running
  coreTop: string
  coreBottom: string
  onPick: (planetId: string) => void
  next?: NextStep
}) {
  const [layer, setLayer] = useState<number | null>(null)
  const [hot, setHot] = useState<string | null>(null)
  const [tilt, setTilt] = useState({ x: 0, y: 0 })

  function onMove(e: PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect()
    setTilt({
      x: ((e.clientX - box.left) / box.width - 0.5) * 14,
      y: ((e.clientY - box.top) / box.height - 0.5) * -10,
    })
  }

  const hotPlanet = planets.find((p) => p.id === hot)
  const caption =
    hotPlanet !== undefined
      ? `${hotPlanet.name} · ${usd(hotPlanet.amountUsd)} · ${WORD[hotPlanet.state]}`
      : layer !== null
        ? `${LAYERS[layer].name}. ${LAYERS[layer].info}`
        : (next?.hint ?? 'Each tranche has to pass four rings before the vault opens. Point at a ring or a tranche.')

  return (
    <div
      className={`solar${live ? ' is-live' : ''}`}
      style={{ '--tx': `${tilt.x}deg`, '--ty': `${tilt.y}deg` } as CSSProperties}
      onPointerMove={onMove}
      onPointerLeave={() => setTilt({ x: 0, y: 0 })}
    >
      <div className="solar-stage">
        <div className="solar-plane">
          {RING.map((size, i) => (
            <div
              key={size}
              className={`solar-ring${i < lit ? ' lit' : ''}${layer === i ? ' hot' : ''}`}
              style={{ width: `${size}%`, height: `${size}%` }}
            />
          ))}
          {planets.map((p, i) => (
            <div
              key={p.id}
              className={`solar-orbit ${p.state}`}
              style={
                {
                  width: `${ORBIT[p.state]}%`,
                  height: `${ORBIT[p.state]}%`,
                  '--a': `${40 + i * (360 / planets.length)}deg`,
                  '--t': `${46 + i * 14}s`,
                } as CSSProperties
              }
            >
              <div className="solar-spin">
                <div className="solar-anchor">
                  <button
                    className={`planet ${p.state}${hot === p.id ? ' hot' : ''}`}
                    onClick={() => onPick(p.id)}
                    onPointerEnter={() => setHot(p.id)}
                    onPointerLeave={() => setHot(null)}
                    onFocus={() => setHot(p.id)}
                    onBlur={() => setHot(null)}
                    aria-label={`${p.name}, ${usd(p.amountUsd)}, ${WORD[p.state]}`}
                  >
                    <span className="planet-body" aria-hidden="true" />
                    <span className="planet-tag"><span className="planet-no">Tranche {i + 1}</span><span className="amount">{usd(p.amountUsd)}</span></span>
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
        <div className="solar-core">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 11V8a5 5 0 0 1 10 0v3M5.5 11h13v9h-13z" />
          </svg>
        </div>
        <p className="solar-readout">
          <strong className="amount">{coreTop}</strong>
          <span>{coreBottom}</span>
        </p>
        <p className="solar-legend">
          <span><i className="dot" /> Each ball is one tranche of the funding</span>
          <span><i className="dot confirmed" /> confirmed</span>
          <span><i className="dot contradicted" /> held</span>
          <span><i className="dot released" /> released</span>
        </p>
        <ul className="solar-layers">
          {LAYERS.map((l, i) => (
            <li key={l.name} className={`${i < lit ? 'lit' : ''}${layer === i ? ' hot' : ''}`}>
              <button onPointerEnter={() => setLayer(i)} onPointerLeave={() => setLayer(null)} onFocus={() => setLayer(i)} onBlur={() => setLayer(null)}>
                {l.name}
              </button>
            </li>
          ))}
        </ul>
      </div>
      {next && (
        <button
          className={`solar-next${next.onClick ? '' : ' is-result'}${next.busy ? ' is-busy' : ''}`}
          onClick={next.onClick}
          disabled={!next.onClick || next.busy}
        >
          {next.label}
        </button>
      )}
      <p className="solar-caption" aria-live="polite">
        {caption}
      </p>
    </div>
  )
}
