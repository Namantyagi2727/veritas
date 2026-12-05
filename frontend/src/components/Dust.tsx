// A quiet field of white dust behind every page. It drifts on its own and moves out of the
// way of the pointer. Decoration only: no data, no clicks.
import { useEffect, useRef } from 'react'

type Mote = { x: number; y: number; vx: number; vy: number; px: number; py: number; r: number; a: number }

export function Dust() {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    let w = 0
    let h = 0
    let motes: Mote[] = []
    let frame = 0
    const pointer = { x: -9999, y: -9999 }
    const dpr = Math.min(window.devicePixelRatio || 1, 2)

    function resize() {
      w = window.innerWidth
      h = window.innerHeight
      canvas!.width = w * dpr
      canvas!.height = h * dpr
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0)
      const count = Math.min(420, Math.round((w * h) / 4200))
      motes = Array.from({ length: count }, () => {
        // Denser toward the edges and a loose band across the middle, thin behind the content.
        const band = Math.random() < 0.45
        return {
          x: Math.random() * w,
          y: band ? h * (0.45 + (Math.random() - 0.5) * 0.25 * Math.random() * 4) : Math.random() * h,
          vx: (Math.random() - 0.5) * 0.12,
          vy: (Math.random() - 0.5) * 0.08,
          px: 0,
          py: 0,
          r: Math.random() < 0.85 ? 1 : 1.6,
          a: 0.25 + Math.random() * 0.6,
        }
      })
    }

    function tick() {
      ctx!.clearRect(0, 0, w, h)
      for (const m of motes) {
        const dx = m.x - pointer.x
        const dy = m.y - pointer.y
        const d2 = dx * dx + dy * dy
        if (d2 < 160 * 160 && d2 > 0.01) {
          const d = Math.sqrt(d2)
          const push = ((160 - d) / 160) * 0.9
          m.px += (dx / d) * push
          m.py += (dy / d) * push
        }
        m.px *= 0.92
        m.py *= 0.92
        m.x += m.vx + m.px
        m.y += m.vy + m.py
        if (m.x < -4) m.x = w + 4
        else if (m.x > w + 4) m.x = -4
        if (m.y < -4) m.y = h + 4
        else if (m.y > h + 4) m.y = -4
        ctx!.fillStyle = `rgba(255,255,255,${m.a})`
        ctx!.fillRect(m.x, m.y, m.r, m.r)
      }
      frame = requestAnimationFrame(tick)
    }

    const onMove = (e: PointerEvent) => {
      pointer.x = e.clientX
      pointer.y = e.clientY
    }
    const onLeave = () => {
      pointer.x = -9999
      pointer.y = -9999
    }

    resize()
    frame = requestAnimationFrame(tick)
    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', onMove)
    document.addEventListener('pointerleave', onLeave)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onMove)
      document.removeEventListener('pointerleave', onLeave)
    }
  }, [])

  return <canvas ref={ref} className="dust" aria-hidden="true" />
}
