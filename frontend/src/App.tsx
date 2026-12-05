import { Suspense, lazy, useCallback, useEffect, useState, type ComponentType } from 'react'
import { getDeals, getHealth, type DataSource, type Health } from './api'
import { Dust } from './components/Dust'
import { TrustStack } from './components/TrustStack'
import { DealList } from './screens/DealList'
import { DealPage } from './screens/DealPage'
import type { DealView } from './types'

// Arnab's attack screen lives in src/attack/ and exports AttackScreen from its index.ts.
// The glob finds it only if that folder exists, so the link and route appear on their own
// once it is merged, and this file builds either way.
const attackLoader = Object.values(
  import.meta.glob<{ AttackScreen: ComponentType }>('./attack/index.ts'),
)[0]
const AttackScreen = attackLoader
  ? lazy(() => attackLoader().then((m) => ({ default: m.AttackScreen })))
  : null

// Tiny hash router: "#/" is the deal list, "#/deals/<id>" is one deal.
function useRoute() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const onChange = () => setHash(window.location.hash)
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  const match = hash.match(/^#\/deals\/([^/]+)/)
  return { dealId: match ? decodeURIComponent(match[1]) : null, attack: hash.startsWith('#/attack') }
}

export default function App() {
  const [deals, setDeals] = useState<DealView[] | null>(null)
  const [source, setSource] = useState<DataSource>('fixtures')
  const { dealId, attack } = useRoute()

  const [health, setHealth] = useState<Health | null>(null)

  const refresh = useCallback(async () => {
    const { data, source } = await getDeals()
    setDeals(data)
    setSource(source)
    setHealth(await getHealth())
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const deal = deals?.find((d) => d.id === dealId)

  // The attack screen is the one dark, full-window moment, so it renders outside the page frame.
  if (attack && AttackScreen) {
    return (
      <Suspense fallback={<p className="quiet app">Opening the attack screen…</p>}>
        <a className="attack-exit" href={deals?.[0] ? `#/deals/${deals[0].id}` : '#/'}>
          ← Back to the deal
        </a>
        <AttackScreen />
      </Suspense>
    )
  }

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="#/">
          Veritas
        </a>
        {AttackScreen && (
          <a className="nav-link" href="#/attack">
            Try an attack
          </a>
        )}
        <span className="status-chips">
          {source === 'fixtures' && <span className="chip">Demo data</span>}
          {health && !health.services?.length && (
            <span className="chip">{health.live_mode ? 'Live search' : 'Saved sources'}</span>
          )}
          {health && !health.services?.length && (
            <span className="chip">Audit log: {health.store === 'mongo' ? 'MongoDB Atlas' : `in ${health.store}`}</span>
          )}
          {health?.kill_switch && !health.services?.length && <span className="chip warn">Kill switch on</span>}
          <span className="chip">Sandbox ledger · no real money</span>
        </span>
      </header>
      <TrustStack health={health} />
      <main>
        {deals === null ? (
          <p className="quiet">Loading deals…</p>
        ) : dealId === null ? (
          <DealList deals={deals} onOpen={(id) => (window.location.hash = `#/deals/${id}`)} />
        ) : deal ? (
          <DealPage key={deal.id} deal={deal} onBack={() => (window.location.hash = '#/')} onRefresh={refresh} />
        ) : (
          <p className="quiet">
            That deal isn't listed. <a href="#/">Back to all deals</a>
          </p>
        )}
      </main>
      <Dust />
    </div>
  )
}
