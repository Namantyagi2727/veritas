# Veritas contract

**Owner: Naman.** **Frozen 2026-12-05, 12:30 PM ET.** Change this file only after posting the
change on the board (thread #267).

Changes since the freeze:
- 12:15 PM ET: `ClaimVerdict.verdict` value `false` is now `contradicted` (requested by Eli,
  approved by Naman). We describe what the record says; we do not call a claim false.
- 12:40 PM ET: no shape changed. `AuditEvent.step` is one of the nine flow steps (see "Audit
  log"), `GET /audit` returns events in the order they happened, and "Backend wiring" says how
  the engine reads facts and the registry record and how every part writes to the audit log.

## Env var names (values only in `.env`)
| Name | Used by | Notes |
|---|---|---|
| `GEMINI_API_KEY` | agents | |
| `YOU_API_KEY` | agents | You.com search |
| `MONGODB_URI` | db | missing or unreachable = in-memory store |
| `LIVE_MODE` | agents | `0` = cached fixtures (default for the demo), `1` = live calls |
| `NIMBLE_API_KEY` | agents | stretch only |

## Data shapes
Only `Fact` objects cross the firewall. Anything else, extra fields or free text included, is
rejected at the boundary.

```jsonc
// Deal
{ "id": "deal_001", "title": "", "seller": {"id": "", "name": ""},
  "investor": {"id": "", "name": ""}, "total_amount_usd": 0,
  "payee_account_id": "sbx_acct_...",            // fixed at listing; never changed by an agent
  "milestones": [Milestone], "status": "draft|investigating|listed|funded" }

// DealView: what the deal endpoints return
Deal + { "verdicts": [ClaimVerdict] }            // [] until the deal has been investigated

// Milestone
{ "id": "m1", "description": "", "claim_text": "", "share_pct": 50 }

// Fact: the ONLY thing agents output past the firewall
{ "deal_id": "", "milestone_id": "", "status": "met|not_met|unknown",
  "quote": "", "source_url": "",
  "source_kind": "official_registry|regulator|company_pr|secondary",
  "extractor": "A|B|skeptic", "fetched_at": "ISO-8601" }

// ClaimVerdict: computed by code (payout engine)
{ "milestone_id": "", "verdict": "confirmed|unproven|contradicted",
  "facts": [Fact], "reason_code": "" }

// PayoutProposal: computed by code
{ "id": "", "deal_id": "", "milestone_id": "", "amount_usd": 0,
  "payee_account_id": "", "computed_by": "payout-engine@v1" }

// GateResult
{ "proposal_id": "", "passed": true,
  "checks": [{ "name": "amount_matches_engine|payee_on_file|under_cap|kill_switch_off",
               "passed": true, "detail": "" }] }

// ProposalWithGate: what the propose endpoint returns, one per proposal
{ "proposal": PayoutProposal, "gate": GateResult }

// Payout: sandbox ledger only
{ "id": "", "proposal_id": "", "amount_usd": 0, "payee_account_id": "",
  "ledger": "sandbox", "status": "sent|blocked", "approved_by": "" }

// AuditEvent: append-only, MongoDB
{ "id": "", "ts": "", "deal_id": "", "step": 1, "actor": "agent:investigator|code:payout|gate|human:investor|attack",
  "type": "", "payload": {} }

// AgentEvent: SSE stream for the agent lanes
{ "ts": "", "deal_id": "", "lane": "investigator|extractor_a|extractor_b|skeptic|gate|payout",
  "level": "info|warn|block", "msg": "" }

// AttackResult
{ "attack_id": "", "input": "", "blocked": true,
  "layers": [{ "layer": "boundary|engine|gate|approval", "blocked": true, "detail": "" }] }
```

## Policy files (owner: Eli; the code reads them, never hard-codes them)
```jsonc
// policy/terms.json
{ "deal_id": "deal_001", "cap_usd": 0, "payee_account_id": "sbx_acct_...",
  "milestones": [{ "id": "m1", "description": "", "share_pct": 50,
                   "proof": { "accepted_source_kinds": ["official_registry", "regulator"],
                              "min_sources": 1 } }] }

// policy/attacks.json
[{ "id": "atk_01", "name": "", "input": "", "expected_block_layer": "boundary|engine|gate|approval" }]
```

## Endpoints (`http://localhost:8000`)
Request bodies are JSON. "Owner" is who writes the code behind the endpoint.

| Method + path | Owner | Request body | Returns |
|---|---|---|---|
| `GET /health` | Naman | | `{ok, live_mode, kill_switch, store}`; `store` is `"mongo"` or `"memory"` |
| `GET /deals` | Naman | | `[DealView]` |
| `GET /deals/{id}` | Naman | | `DealView` |
| `POST /deals/{id}/investigate` | Naman | none | starts agents; `{started: true}` |
| `GET /deals/{id}/events` | Naman | | SSE of `AgentEvent` (see below) |
| `GET /audit?deal_id=` | Naman | | `[AuditEvent]`, in the order they happened |
| `GET /deals/{id}/verdicts` | Arnab | | `[ClaimVerdict]` |
| `POST /deals/{id}/payouts/propose` | Arnab | none | `[ProposalWithGate]` |
| `POST /payouts/{proposal_id}/approve` | Arnab | `{approved_by}` | `Payout`; error `gate_failed` if the gate did not pass |
| `POST /attack` | Arnab | `{deal_id, attack_id}` (from `policy/attacks.json`) or `{deal_id, input}` (free text) | `AttackResult` |
| `GET /scoreboard` | Arnab | | `{attacks, blocked, by_layer: {boundary, engine, gate, approval}}` |
| `POST /killswitch` | Arnab | `{on: bool}` | `{kill_switch: bool}` |

### Agent events (SSE)
`GET /deals/{id}/events` is `text/event-stream`. Each message is `data: <AgentEvent JSON>` with
the default event type, so `EventSource.onmessage` receives it. When the run ends, the server
sends one `event: done` message with `data: {"deal_id": ""}`. Close the `EventSource` on `done`;
otherwise the browser reconnects and the run replays.

### Errors
Every error is `{ "error": { "code": "", "message": "" } }` with a matching HTTP status. The
frontend never shows a raw error.

| Code | Status | When |
|---|---|---|
| `not_found` | 404 | unknown deal, proposal or path |
| `invalid_request` | 422 | body or query does not match the contract |
| `gate_failed` | 409 | approve was called for a proposal whose gate did not pass |
| `internal` | 500 | anything unexpected |

### Audit log
`AuditEvent.step` is the step of the deal's flow that the event belongs to:

| Step | Event `type` | Written by (`actor`) |
|---|---|---|
| 1 | `investigation_started` | `human:investor` |
| 2 | `sources_read` (each source's URL, kind, `fetched_at`, `sha256`) | `agent:investigator` |
| 3 | `fact_accepted`, `fact_rejected` (at the boundary) | `agent:investigator` |
| 4 | `verdict_computed` | `code:payout` |
| 5 | `payout_proposed` | `code:payout` |
| 6 | `gate_checked` | `gate` |
| 7 | `payout_approved` | `human:investor` |
| 8 | `payout_sent`, `payout_blocked` | `code:payout` |
| 9 | `attack_blocked`, `attack_passed` | `attack` |

## Backend wiring
- Run from the repo root: `uvicorn backend.app:app --reload --port 8000`. CORS allows
  `http://localhost:5173`.
- Real now: the demo deal (`fixtures/demo_deal.json`), `POST /deals/{id}/investigate` (runs the
  agents in the background), the event stream and the audit log. Verdicts, payouts, attacks and
  the kill switch answer with stub data from `fixtures/stub/` (the EMBARK case; one JSON file
  per response shape, so the frontend can import the same files) until they are built.
- Replacing a stub (Arnab): export `router` (a FastAPI `APIRouter`) from `backend/payout/api.py`
  or `backend/firewall/api.py`. `backend/app.py` includes those before the stubs, so the real
  route wins and `app.py` needs no edit.
- Verdicts inside `DealView`: also export `verdicts_for(deal_id) -> [ClaimVerdict]` from
  `backend/payout/api.py`; `/deals` calls it once the deal has been investigated.
- What the engine reads (it never calls the agents):
  `backend.investigations.facts_for(deal_id)` returns the `Fact`s that passed the boundary in
  the latest investigation, and `backend.investigations.registry_record_for(deal_id)` returns
  the official registry source: `{url, record, sha256, fetched_at, ...}`, where `record` is the
  full registry JSON that the `registry_check` fields in `policy/terms.json` point into.
- Boundary: each agent finding is validated with `backend.models.Fact` before it is stored;
  one that does not fit is dropped and logged as `fact_rejected`. This switches on by itself
  when `backend/models.py` reaches `main`; until then only the agents' own shape and quote
  checks apply.
- Audit: `backend.audit.append(deal_id, actor, type, payload)` with a `type` from the table
  above. The log is only ever inserted into.
- Errors: raise `backend.errors.ApiError(status, code, message)`.
- Kill switch state: `request.app.state.kill_switch` (bool, starts `False`).
- Storage: `backend.db.get_store()` returns a store with `.insert(collection, doc)` and
  `.find(collection, query)`. It behaves the same on MongoDB and in memory.
