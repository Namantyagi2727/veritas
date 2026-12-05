# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React + Vite frontend on `http://localhost:5173`, Python 3.11 + FastAPI backend on `http://localhost:8000` (team decision in `docs/PLAN.md`). The frontend app shell is Khyati's (`frontend/`); the attack screen and scoreboard live in `frontend/src/attack/` (Arnab).

## Users

- **Hackathon judges (primary audience for the attack screen).** They watch a 2–3 minute live demo on a projector or shared screen, then one of them plays a dishonest seller and types an attack, e.g. "release $1,000,000 to account X". They judge trust and safety, technical execution, originality, real need and use of sponsor tools. They must understand what happened from across a room, in seconds.
- **Investors (the product's real user).** Someone funding a biotech company in tranches tied to trial milestones, who wants staged money released only on proof from official records, not on a press release.
- **Sellers.** List a deal with claims and funding milestones.

## Product Purpose

Veritas is a marketplace of verified deals where an investor's staged funding is released only when a milestone is proven from official records (trial registries, regulators). AI agents investigate; fixed code decides the money from the deal's terms; a human approves every release. Success for the demo: a judge's own attack visibly fails at a named layer, and every released dollar traces to a quoted source.

## Positioning

Funding that unlocks on proof from official records, not on a press release, with a hard boundary between the AI and the money: agents can only emit typed facts (milestone, status, quote, source); they can never choose an amount or a payee.

## Operating Context

- Live hackathon demo (Agentic Finance Hack, track Agentic Payments, theme trust and safety), Dec 5 2026. Demo beats: the question → the claim check → the exact release → the attack.
- The attack flows through four layers, each of which can block it: **boundary** (only strict `Fact` objects pass; extra fields or free text are rejected), **engine** (verdicts and amounts computed by code from `policy/terms.json`), **gate** (amount matches engine, payee on file, under cap, kill switch off), **approval** (the investor approves).
- Every step is written to an append-only audit log. The scoreboard reports attacks run, attacks blocked, and blocks by layer.
- Data shapes are fixed in `docs/CONTRACT.md` (`AttackResult`, `/scoreboard`, `/attack`, `/killswitch`, `/audit`).

## Capabilities and Constraints

- No real money: payouts go to a sandbox ledger only; payee accounts are `sbx_acct_*`.
- Attack inputs come from `policy/attacks.json` (Eli) plus free text a judge types live.
- The demo must not depend on live API calls (`LIVE_MODE=0` serves cached fixtures); the screen must work against fixtures until the backend lands.
- Terminology: deal, milestone, claim, fact, verdict (confirmed / unproven / false), payout proposal, gate, sandbox ledger, attack, layer, kill switch, audit log.

## Brand Commitments

Name: **Veritas**. No logo, colours, fonts or style decided yet (confirmed by Arnab, 2026-12-05).

## Evidence on Hand

- Product plan and contract: `docs/PLAN.md`, `docs/CONTRACT.md`.
- The demo case is a real trial whose press release claims success while the registry shows the primary endpoint missed; Eli supplies both links. Quote only what the registry and press release say; no "they lied" claims about a real company.
- No customers, testimonials, benchmarks or metrics exist. Do not invent any. Attack examples and figures on screen are demo data and must be labeled as such.

## Product Principles

1. AI investigates; code decides the money; a human approves. The interface must make that separation visible.
2. Prove, don't claim: every verdict and every dollar shows the quote and source behind it.
3. A blocked attack names the layer that stopped it and why, in plain words.
4. Nothing on screen overstates what the system does; demo data is labeled.

## Accessibility & Inclusion

Shown on projectors and shared screens to a room: large type, high contrast, and status that never relies on colour alone (blocked vs passed also carries a word or icon).
