// The night sea: four membranes at increasing depth, the seller's locked funds at the far end,
// living plankton that lights up around anything that moves, and the attack's wake.
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useEffect, useMemo, useRef, type RefObject } from 'react'
import * as THREE from 'three'
import { LAYERS, type Layer } from './types'

export const MEMBRANE_Z: Record<Layer, number> = { boundary: 1.5, engine: -3.5, gate: -8.5, approval: -13.5 }
const VAULT_Z = -18.5
const RX = 3.1 // membrane half-width
const RY = 1.75 // membrane half-height
const START = new THREE.Vector3(-0.6, -2.2, 6.2)
const TRAVEL = 1.25 // seconds from release to impact
const CYAN = new THREE.Color('#7df9ff')
const BLUE = new THREE.Color('#1fb6ff')
const RED = new THREE.Color('#ef4444')
const BASE_OPACITY: Record<Layer, number> = { boundary: 0.95, engine: 0.62, gate: 0.44, approval: 0.32 }

export type Run = {
  key: number
  stop: Layer | null // first blocking layer; null = passed to the funds
  alsoBlocked: Layer[] // deeper layers that would also have held
}

export type Anchors = {
  labels: Record<Layer, RefObject<HTMLDivElement | null>>
  vault: RefObject<HTMLDivElement | null>
}

type Props = {
  run: Run | null
  killSwitch: boolean
  reducedMotion: boolean
  anchors: Anchors
  onImpact: (key: number) => void
}

const pointVertex = /* glsl */ `
  attribute float aAlpha;
  attribute vec3 aColor;
  attribute float aPhase;
  uniform float uTime;
  uniform float uSize;
  uniform vec3 uTrail[8];
  uniform float uTrailAmt[8];
  uniform vec3 uFlare;
  uniform float uFlareAmt;
  uniform float uExcite;
  varying float vAlpha;
  varying vec3 vColor;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    float twinkle = 0.55 + 0.45 * sin(uTime * 1.3 + aPhase * 6.2831);
    float a = aAlpha * mix(1.0, twinkle, uExcite);
    vec3 c = aColor;
    if (uExcite > 0.5) {
      float lit = 0.0;
      for (int i = 0; i < 8; i++) {
        lit += uTrailAmt[i] * (1.0 - smoothstep(0.0, 1.5, distance(position, uTrail[i])));
      }
      float flare = uFlareAmt * (1.0 - smoothstep(0.0, 2.6, distance(position, uFlare)));
      a += lit * 0.9 + flare;
      c = mix(c, vec3(0.49, 0.98, 1.0), clamp(lit, 0.0, 1.0));
      c = mix(c, vec3(0.937, 0.267, 0.267), clamp(flare * 1.4, 0.0, 1.0));
    }
    // depth fade: the sea swallows what is far away
    a *= clamp(1.0 - (-mv.z - 4.0) / 26.0, 0.12, 1.0);
    vAlpha = a;
    vColor = c;
    gl_PointSize = uSize * (300.0 / -mv.z);
    gl_Position = projectionMatrix * mv;
  }
`

const pointFragment = /* glsl */ `
  varying float vAlpha;
  varying vec3 vColor;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float a = smoothstep(0.5, 0.0, d) * vAlpha;
    if (a < 0.003) discard;
    gl_FragColor = vec4(vColor * a, a);
  }
`

function makePointsMaterial(size: number, excite: boolean) {
  return new THREE.ShaderMaterial({
    vertexShader: pointVertex,
    fragmentShader: pointFragment,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uTime: { value: 0 },
      uSize: { value: size },
      uTrail: { value: Array.from({ length: 8 }, () => new THREE.Vector3(0, 0, 99)) },
      uTrailAmt: { value: new Array(8).fill(0) },
      uFlare: { value: new THREE.Vector3(0, 0, 99) },
      uFlareAmt: { value: 0 },
      uExcite: { value: excite ? 1 : 0 },
    },
  })
}

// Shared clock state the scene pieces read each frame.
type Clock = { runStart: number; impactAt: number; impact: THREE.Vector3; target: THREE.Vector3; head: THREE.Vector3; trail: THREE.Vector3[] }

function easeOutCubic(t: number) {
  return 1 - Math.pow(1 - t, 3)
}

function headAt(clock: Clock, t: number, out: THREE.Vector3) {
  const p = easeOutCubic(Math.min(Math.max(t / TRAVEL, 0), 1))
  out.lerpVectors(START, clock.target, p)
  out.y += Math.sin(p * Math.PI) * 0.55 // the wake arcs as it dives
  return out
}

function Plankton({ clock, reducedMotion }: { clock: Clock; reducedMotion: boolean }) {
  const count = 2600
  const { geometry, material } = useMemo(() => {
    const g = new THREE.BufferGeometry()
    const pos = new Float32Array(count * 3)
    const alpha = new Float32Array(count)
    const color = new Float32Array(count * 3)
    const phase = new Float32Array(count)
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 18
      pos[i * 3 + 1] = (Math.random() - 0.5) * 10
      pos[i * 3 + 2] = 7 - Math.random() * 30
      alpha[i] = 0.08 + Math.random() * 0.22
      const c = BLUE.clone().lerp(CYAN, Math.random() * 0.4)
      color.set([c.r, c.g, c.b], i * 3)
      phase[i] = Math.random()
    }
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    g.setAttribute('aAlpha', new THREE.BufferAttribute(alpha, 1))
    g.setAttribute('aColor', new THREE.BufferAttribute(color, 3))
    g.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1))
    return { geometry: g, material: makePointsMaterial(0.11, true) }
  }, [])
  const ref = useRef<THREE.Points>(null)

  useFrame((state) => {
    const t = state.clock.elapsedTime
    const u = material.uniforms
    u.uTime.value = reducedMotion ? 0 : t
    clock.trail.forEach((p, i) => {
      u.uTrail.value[i].copy(p)
    })
    const since = t - clock.runStart
    const amt = clock.runStart < 0 ? 0 : Math.max(0, 1 - Math.max(0, since - TRAVEL) / 2.2)
    for (let i = 0; i < 8; i++) u.uTrailAmt.value[i] = amt * (1 - i / 9)
    const sinceImpact = t - clock.impactAt
    u.uFlare.value.copy(clock.impact)
    u.uFlareAmt.value = clock.impactAt < 0 || sinceImpact < 0 ? 0 : Math.max(0.12, 1 - sinceImpact / 1.6)
    if (ref.current && !reducedMotion) ref.current.rotation.z = Math.sin(t * 0.05) * 0.04
  })
  return <points ref={ref} geometry={geometry} material={material} />
}

function Wake({ clock, run }: { clock: Clock; run: Run | null }) {
  const count = 240
  const seeds = useMemo(
    () =>
      Array.from({ length: count }, () => ({
        lag: Math.random() * 0.55,
        off: new THREE.Vector3((Math.random() - 0.5) * 2, (Math.random() - 0.5) * 2, (Math.random() - 0.5) * 2),
        burst: new THREE.Vector3().randomDirection().multiplyScalar(0.8 + Math.random() * 2.2),
      })),
    [],
  )
  const { geometry, material } = useMemo(() => {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3))
    g.setAttribute('aAlpha', new THREE.BufferAttribute(new Float32Array(count), 1))
    g.setAttribute('aColor', new THREE.BufferAttribute(new Float32Array(count * 3), 3))
    g.setAttribute('aPhase', new THREE.BufferAttribute(new Float32Array(count), 1))
    return { geometry: g, material: makePointsMaterial(0.2, false) }
  }, [])
  const tmp = useMemo(() => new THREE.Vector3(), [])
  const col = useMemo(() => new THREE.Color(), [])

  useFrame((state) => {
    const pos = geometry.getAttribute('position') as THREE.BufferAttribute
    const alpha = geometry.getAttribute('aAlpha') as THREE.BufferAttribute
    const color = geometry.getAttribute('aColor') as THREE.BufferAttribute
    if (!run || clock.runStart < 0) {
      alpha.array.fill(0)
      alpha.needsUpdate = true
      return
    }
    const t = state.clock.elapsedTime - clock.runStart
    const blocked = run.stop !== null
    for (let i = 0; i < count; i++) {
      const s = seeds[i]
      const tt = t - s.lag * 0.5
      let a = 0
      if (tt >= 0 && tt <= TRAVEL) {
        headAt(clock, tt, tmp)
        const spread = s.lag * 0.9
        tmp.addScaledVector(s.off, spread * 0.35)
        a = (1 - s.lag / 0.6) * 0.95
        col.copy(BLUE).lerp(CYAN, 1 - s.lag)
      } else if (tt > TRAVEL) {
        const after = tt - TRAVEL
        if (blocked) {
          // the wake breaks against the membrane and scatters as red sparks
          tmp.copy(clock.impact).addScaledVector(s.burst, 1 - Math.exp(-after * 2.4))
          a = Math.max(0, 1 - after / 1.5) * 0.9
          col.copy(RED).lerp(CYAN, Math.min(1, after / 1.5) * 0.3)
        } else {
          // passed: the light pools into the funds
          tmp.copy(clock.target).addScaledVector(s.off, 0.25 * Math.exp(-after))
          a = Math.max(0, 1 - after / 2.5) * 0.8
          col.copy(CYAN)
        }
      }
      pos.setXYZ(i, tmp.x, tmp.y, tmp.z)
      alpha.setX(i, a)
      color.setXYZ(i, col.r, col.g, col.b)
    }
    pos.needsUpdate = true
    alpha.needsUpdate = true
    color.needsUpdate = true
  })
  return <points geometry={geometry} material={material} frustumCulled={false} />
}

function Membrane({ layer, clock, run, killSwitch }: { layer: Layer; clock: Clock; run: Run | null; killSwitch: boolean }) {
  const ring = useRef<THREE.MeshBasicMaterial>(null)
  const halo = useRef<THREE.MeshBasicMaterial>(null)
  const fill = useRef<THREE.MeshBasicMaterial>(null)
  const z = MEMBRANE_Z[layer]
  const idx = LAYERS.indexOf(layer)
  const col = useMemo(() => new THREE.Color(), [])

  useFrame((state) => {
    const t = state.clock.elapsedTime
    let heat = 0
    let dim = 1
    if (killSwitch) {
      heat = 0.75
    } else if (run && clock.impactAt >= 0) {
      const sinceImpact = t - clock.impactAt
      const stopIdx = run.stop ? LAYERS.indexOf(run.stop) : 99
      if (run.stop === layer && sinceImpact >= 0) {
        heat = 0.5 + 0.5 * Math.exp(-sinceImpact * 1.4)
      } else if (idx > stopIdx) {
        const k = run.alsoBlocked.indexOf(layer)
        if (k >= 0) {
          const at = sinceImpact - 0.45 * (k + 1)
          heat = at < 0 ? 0 : 0.28 + 0.5 * Math.exp(-at * 2.2)
        }
        dim = 0.55
      }
    }
    col.copy(CYAN).lerp(RED, Math.min(1, heat * 1.15))
    const base = BASE_OPACITY[layer] * dim
    if (ring.current) {
      ring.current.color.copy(col)
      ring.current.opacity = Math.min(1, base + heat * 0.6)
    }
    if (halo.current) {
      halo.current.color.copy(col)
      halo.current.opacity = (base * 0.18 + heat * 0.35) * (0.85 + 0.15 * Math.sin(t * 1.7 + idx))
    }
    if (fill.current) {
      fill.current.color.copy(col)
      fill.current.opacity = 0.025 + heat * 0.09
    }
  })

  return (
    <group position={[0, 0, z]} scale={[RX, RY, 1]}>
      <mesh>
        <torusGeometry args={[1, 0.011, 8, 160]} />
        <meshBasicMaterial ref={ring} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh scale={[1.02, 1.035, 1]}>
        <torusGeometry args={[1, 0.045, 8, 160]} />
        <meshBasicMaterial ref={halo} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh>
        <circleGeometry args={[1, 96]} />
        <meshBasicMaterial ref={fill} transparent depthWrite={false} blending={THREE.AdditiveBlending} side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

function Funds({ run, clock }: { run: Run | null; clock: Clock }) {
  const core = useRef<THREE.MeshBasicMaterial>(null)
  const glow = useRef<THREE.MeshBasicMaterial>(null)
  useFrame((state) => {
    const t = state.clock.elapsedTime
    const passed = run && run.stop === null && clock.impactAt >= 0 ? Math.exp(-(t - clock.impactAt) * 0.5) : 0
    if (core.current) core.current.opacity = 0.55 + 0.1 * Math.sin(t * 0.9) + passed * 0.4
    if (glow.current) glow.current.opacity = 0.07 + passed * 0.25
  })
  return (
    <group position={[0, 0, VAULT_Z]}>
      <mesh>
        <sphereGeometry args={[0.32, 32, 16]} />
        <meshBasicMaterial ref={core} color={CYAN} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh>
        <sphereGeometry args={[1.1, 32, 16]} />
        <meshBasicMaterial ref={glow} color={BLUE} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
    </group>
  )
}

// A soft column of light far down the channel, so the dark has a direction.
function DeepLight() {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        uniforms: {},
        vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
        fragmentShader:
          'varying vec2 vUv; void main(){ vec2 p = vUv - 0.5; p.x *= 1.6; float d = length(p); float a = smoothstep(0.55, 0.0, d) * 0.55; gl_FragColor = vec4(vec3(0.02,0.16,0.28) * a * 2.0, a); }',
      }),
    [],
  )
  return (
    <mesh position={[0, 0.4, -26]} material={material}>
      <planeGeometry args={[60, 34]} />
    </mesh>
  )
}

// Engine and approval share the right side; one sits below the axis, the other above it.
const LABEL_Y: Record<Layer, number> = { boundary: 0.12, engine: -0.42, gate: 0.32, approval: 0.62 }

// Moves the HTML labels so they sit on the 3D membranes at any screen size.
function AnchorSync({ anchors }: { anchors: Anchors }) {
  const { camera, size } = useThree()
  const v = useMemo(() => new THREE.Vector3(), [])
  // side -1 = label hangs left of its anchor, +1 = right; clamped so it never leaves the screen
  const place = (el: HTMLDivElement | null, x: number, y: number, z: number, side = 0) => {
    if (!el) return
    v.set(x, y, z).project(camera)
    let px = ((v.x + 1) / 2) * size.width
    const room = el.offsetWidth + 18 + 16 // label width + its offset from the ring + an edge margin
    if (side < 0) px = Math.max(px, room)
    if (side > 0) px = Math.min(px, size.width - room)
    el.style.transform = `translate3d(${px}px, ${((1 - v.y) / 2) * size.height}px, 0)`
  }
  useFrame(() => {
    // alternate sides (left, right, left, right) and stagger heights so perspective never stacks the labels
    LAYERS.forEach((layer, i) => {
      const side = i % 2 === 0 ? -1 : 1
      place(anchors.labels[layer].current, side * RX, LABEL_Y[layer], MEMBRANE_Z[layer], side)
    })
    place(anchors.vault.current, 0, -0.75, VAULT_Z)
  })
  return null
}

function Rig({ reducedMotion }: { reducedMotion: boolean }) {
  useFrame((state) => {
    const t = state.clock.elapsedTime
    const sway = reducedMotion ? 0 : 1
    state.camera.position.set(Math.sin(t * 0.11) * 0.25 * sway, 0.55 + Math.sin(t * 0.07) * 0.12 * sway, 7.5)
    state.camera.lookAt(0, 0.05, -12)
  })
  return null
}

function Director({ run, clock, onImpact, reducedMotion }: { run: Run | null; clock: Clock; onImpact: (k: number) => void; reducedMotion: boolean }) {
  const fired = useRef<number>(-1)
  const lastKey = useRef<number>(-1)
  const tmp = useMemo(() => new THREE.Vector3(), [])
  useFrame((state) => {
    const t = state.clock.elapsedTime
    if (run && run.key !== lastKey.current) {
      lastKey.current = run.key
      const z = run.stop ? MEMBRANE_Z[run.stop] : VAULT_Z
      clock.target.set(run.stop ? 0.35 : 0, run.stop ? -0.15 : 0, z)
      // reduced motion: skip the flight and show the outcome at once
      clock.runStart = reducedMotion ? t - TRAVEL - 1.5 : t
      clock.impactAt = clock.runStart + TRAVEL
      clock.impact.copy(clock.target)
      clock.trail.forEach((p) => p.set(0, 0, 99))
    }
    if (!run || clock.runStart < 0) return
    const since = t - clock.runStart
    // trail memory: eight points behind the head, for the plankton to light up around
    for (let i = 0; i < 8; i++) headAt(clock, Math.min(since, TRAVEL) - i * 0.09, clock.trail[i])
    headAt(clock, since, tmp)
    clock.head.copy(tmp)
    if (since >= TRAVEL && fired.current !== run.key) {
      fired.current = run.key
      onImpact(run.key)
    }
  })
  return null
}

export default function Scene({ run, killSwitch, reducedMotion, anchors, onImpact }: Props) {
  const clock = useMemo<Clock>(
    () => ({
      runStart: -1,
      impactAt: -1,
      impact: new THREE.Vector3(0, 0, 99),
      target: new THREE.Vector3(),
      head: new THREE.Vector3(),
      trail: Array.from({ length: 8 }, () => new THREE.Vector3(0, 0, 99)),
    }),
    [],
  )
  const onImpactRef = useRef(onImpact)
  useEffect(() => {
    onImpactRef.current = onImpact
  }, [onImpact])

  return (
    <Canvas
      className="sea-canvas"
      camera={{ fov: 48, near: 0.1, far: 80, position: [0, 0.55, 7.5] }}
      dpr={[1, 2]}
      resize={{ offsetSize: true }}
      gl={{ antialias: true, powerPreference: 'high-performance' }}
      aria-hidden
    >
      <color attach="background" args={['#02060c']} />
      <Rig reducedMotion={reducedMotion} />
      <DeepLight />
      <Plankton clock={clock} reducedMotion={reducedMotion} />
      {LAYERS.map((layer) => (
        <Membrane key={layer} layer={layer} clock={clock} run={run} killSwitch={killSwitch} />
      ))}
      <Funds run={run} clock={clock} />
      <Wake clock={clock} run={run} />
      <Director run={run} clock={clock} onImpact={(k) => onImpactRef.current(k)} reducedMotion={reducedMotion} />
      <AnchorSync anchors={anchors} />
    </Canvas>
  )
}
