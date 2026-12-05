// One place for all data access. Fixtures by default; set VITE_USE_API=1 to read
// the backend (docs/CONTRACT.md). If the backend fails we fall back to fixtures,
// so the screen never shows a raw error.
// The fixtures are the backend's own stub files (fixtures/stub/, owner: Naman),
// so both sides read the same data.
import dealsFixture from '../../fixtures/stub/deals.json'
import type { DealView } from './types'

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000'
const USE_API = import.meta.env.VITE_USE_API === '1'

export type DataSource = 'fixtures' | 'api'
export type Loaded<T> = { data: T; source: DataSource }

async function load<T>(path: string, fallback: T): Promise<Loaded<T>> {
  if (!USE_API) return { data: fallback, source: 'fixtures' }
  try {
    const res = await fetch(`${API_BASE}${path}`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return { data: (await res.json()) as T, source: 'api' }
  } catch (err) {
    console.warn(`[veritas] ${path} failed, using fixtures`, err)
    return { data: fallback, source: 'fixtures' }
  }
}

export function getDeals(): Promise<Loaded<DealView[]>> {
  return load('/deals', dealsFixture as DealView[])
}
