---
version: 1
slug: "frontend-src-attack"
primary_target: "frontend/src/attack"
related_targets: []
---

# Attack scene (frontend/src/attack/)

Scope: the attack screen and scoreboard of Veritas. Mode: Experience (the judge is inside the work: a live 3D scene that is itself the demo beat "the attack").
Audience: hackathon judges watching a projector in a lit hall; one judge plays the seller and types an attack. Task: submit an attack (free text or a roster attack from policy/attacks.json) and see, in seconds, which layer stopped it and why, and that $0 moved.
Data: POST /attack {deal_id, attack_id | input} -> AttackResult; GET /scoreboard -> {attacks, blocked, by_layer}; POST /killswitch {on}. Falls back to fixtures/stub when the API is down.
Constraints: no real money (sandbox ledger), demo data labeled, no claims about the real company, reduced-motion still, status never by colour alone, React 19 + TypeScript + plain CSS (Khyati's app), deps limited to three, @react-three/fiber, motion.
Memorable moment: the judge's own $1,000,000 instruction becoming a wake of light that dies against a glowing membrane.

## Direction contract

THESIS: Defense in depth made physical: the four firewall layers are membranes at increasing depth in a night sea, and an attack is a wake of living light that flares and dies at the membrane that stops it. It refuses the category's dark SOC dashboard of KPI tiles and red/green pills.

OWN-WORLD: Black night water (#02060c) with a faint deep-blue column of light; plankton blue (#1fb6ff) is money or input moving, cyan trace (#7df9ff) is fading memory and resting labels, flare red (#ff5a36) is a block and nothing else; type is thin luminous Sora set wide-tracked in caps for layer names, Sora regular for prose, Martian Mono only for data (ids, amounts, field names). Membranes are thin glowing elliptical rings with a faint caustic fill, never boxes.

STORY: The judge sees the seller's funds locked at the bottom of a lit channel behind four labeled membranes; types or picks an attack; watches it streak in as a blue wake; it hits a membrane, flares red, the caption "BLOCKED · <LAYER>" resolves with the exact proof (rejected field, computed amount, failed gate check), downstream membranes stay dark as "never reached", the scoreboard rolls, and "RELEASED TO ATTACKER $0" holds. They understand the AI never touched the money.

FIRST VIEWPORT: Full-bleed WebGL scene, camera looking down the channel; four membranes stacked in depth centered, labels above each; locked funds glow at the vanishing point with the payee id. Top edge: VERITAS wordmark left, sandbox badge, kill switch toggle, per-layer scoreboard right (Counter). Bottom: attack console centered (textarea + RELEASE button, ClickSpark), roster chips above it; RUN ### bottom-left, RELEASED TO ATTACKER $ bottom-right. Primary action: RELEASE.

FORM: Challenger world fused with the product (Night Sea, catalog reefs-bioluminescent-nocturnal-plankton-wake-stars), leader of the bolder re-roll, round 1. seed:529cbc069e8347f0. Raises: deeper layers on deeper planes (WPA), three-digit run address (teletext), fixed roster furniture (character catalog), two-light discipline (risograph). Signature interaction: the wake travelling and dying at the blocking membrane; motion grammar: everything rests dark, light only appears where something moves, and fades over ~1.5 s.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
