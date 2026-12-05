# Veritas contract

**Owner: Naman.** **Frozen 2026-12-05, 12:30 PM ET.** Change this file only after posting the
change on the board (thread #267).

Changes since the freeze:
- 12:15 PM ET: `ClaimVerdict.verdict` value `false` is now `contradicted` (requested by Eli,
  approved by Naman). We describe what the record says; we do not call a claim false.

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
| `GET /audit?deal_id=` | Naman | | `[AuditEvent]`, ordered by `step` |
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

## Backend wiring
- Run from the repo root: `uvicorn backend.app:app --reload --port 8000`. CORS allows
  `http://localhost:5173`.
- Until an endpoint is built, it answers with stub data from `fixtures/stub/` (one JSON file per
  response shape, so the frontend can import the same files).
- Replacing a stub (Arnab): export `router` (a FastAPI `APIRouter`) from `backend/payout/api.py`
  or `backend/firewall/api.py`. `backend/app.py` includes those before the stubs, so the real
  route wins and `app.py` needs no edit.
- Errors: raise `backend.errors.ApiError(status, code, message)`.
- Kill switch state: `request.app.state.kill_switch` (bool, starts `False`).
- Storage: `backend.db.get_store()` returns a store with `.insert(collection, doc)` and
  `.find(collection, query)`. It behaves the same on MongoDB and in memory.
