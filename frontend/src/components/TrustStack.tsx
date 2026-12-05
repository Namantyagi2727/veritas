import type { Health } from '../api'

// One slim row that shows what each outside service is doing right now. Every word comes from
// the backend's GET /health; nothing here is hard-coded as "on". A grey dot means the service
// is not live and the text says what is used instead.
export function TrustStack({ health }: { health: Health | null }) {
  if (!health?.services?.length) return null
  return (
    <div className="trust-stack" aria-label="Services in use right now">
      {health.services.map((service) => (
        <span key={service.id} className={service.live ? 'trust-item live' : 'trust-item'}>
          <span className="trust-dot" aria-hidden="true" />
          <strong>{service.label}</strong>
          <span>{service.detail}</span>
        </span>
      ))}
      <span className={health.kill_switch ? 'trust-item warn' : 'trust-item live'}>
        <span className="trust-dot" aria-hidden="true" />
        <strong>Kill switch</strong>
        <span>{health.kill_switch ? 'on · nothing is released' : 'off'}</span>
      </span>
    </div>
  )
}
