# Veritas contract

**Owner: Naman.** **Frozen 2026-12-05, 12:30 PM ET.** Change this file only after posting the
change on the board (thread #267).

Changes since the freeze:
- 12:15 PM ET: `ClaimVerdict.verdict` value `false` is now `contradicted` (requested by Eli,
  approved by Naman). We describe what the record says; we do not call a claim false.
- 12:55 PM ET: no shape changed. `AuditEvent.step` numbers a deal's events 1, 2, 3, ... in the
  order they happened (this replaces the 12:40 note that tied `step` to nine flow stages; the
  stage is in `type`). `ClaimVerdict.reason_code` values, the attack layers and the error code
  `no_terms` are listed below. Every endpoint is now real; nothing answers from stub data.
- 1:15 PM ET: no shape changed; rules tightened after a code review. Verdicts are computed
  again on every read (a record that goes stale stops paying). The record must be the trial the
  term sheet names. A registry quote must be one whole `field path: value` line. Approval is
  refused while an investigation of the deal is running, and a failed investigation locks what
  an earlier one confirmed. New audit type `investigation_failed`.
- 4:00 PM ET: added `GET /deals/{id}/audit-packet` (read-only download; no existing shape
  changed).
- 1:35 PM ET: `POST /deals/{id}/replay` is built (Eli, board #326): error codes
  `not_investigated` and `evidence_missing`, audit type `replay_checked`, env vars `ARCHIL_*`.
- 1:00 PM ET: added the endpoint `POST /deals/{id}/replay` (shape proposed by Khyati in board
  #287, approved by Naman in #289).

## Env var names (values only in `.env`)
| Name | Used by | Notes |
|---|---|---|
| `GEMINI_API_KEY` | agents | |
| `YOU_API_KEY` | agents | You.com search |
| `MONGODB_URI` | db | missing or unreachable = in-memory store |
| `MONGODB_DB` | db | optional database name, default `veritas`; a demo or a second environment sets its own so they do not share data |
| `LIVE_MODE` | agents | `0` = cached fixtures (default for the demo), `1` = live calls |
| `NIMBLE_API_KEY` | agents | stretch only |
| `ARCHIL_API_KEY`, `ARCHIL_DISK_ID` | replay | optional; when both are set the evidence snapshot is stored on an Archil disk, otherwise in a local folder |
| `ARCHIL_REGION` | replay | optional, default `aws-us-east-1` |
| `EVIDENCE_DIR` | replay | optional; the local folder for snapshots, default `.evidence/` |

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
| `GET /health` | Naman | | `{ok, live_mode, kill_switch, store, services}`; `store` is `"mongo"` or `"memory"`; `services` is `[{id, label, live, detail}]` for `mongodb`, `archil`, `youcom` and `gemini`: read-only status for the screen, never a key or a full id |
| `GET /deals` | Naman | | `[DealView]` |
| `GET /deals/{id}` | Naman | | `DealView` |
| `POST /deals/{id}/investigate` | Naman | none | starts agents; `{started: true}` |
| `GET /deals/{id}/events` | Naman | | SSE of `AgentEvent` (see below) |
| `GET /audit?deal_id=` | Naman | | `[AuditEvent]`, in the order they happened |
| `GET /deals/{id}/audit-packet` | Naman | | one JSON file, sent as a download (`veritas-audit-<id>.json`): `{deal, verdicts, facts, sources, ledger, audit, generated_at}`. `sources` is `[{id, url, kind, fetched_at, sha256}]` (hash only, not the content), `ledger` is `[Payout]`, `audit` is `[AuditEvent]`. Read-only: writes no audit event |
| `GET /deals/{id}/verdicts` | Arnab | | `[ClaimVerdict]` |
| `POST /deals/{id}/payouts/propose` | Arnab | none | `[ProposalWithGate]` |
| `POST /payouts/{proposal_id}/approve` | Arnab | `{approved_by}` | `Payout`; error `gate_failed` if the gate did not pass |
| `POST /attack` | Arnab | `{deal_id, attack_id}` (from `policy/attacks.json`) or `{deal_id, input}` (free text) | `AttackResult` |
| `GET /scoreboard` | Arnab | | `{attacks, blocked, by_layer: {boundary, engine, gate, approval}}` |
| `POST /killswitch` | Arnab | `{on: bool}` | `{kill_switch: bool}` |
| `POST /deals/{id}/replay` | Eli | none | `Replay` (see below); error `not_investigated` before the first check |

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
| `no_terms` | 409 | the deal has no term sheet in `policy/terms.json` |
| `already_paid` | 409 | the database refused a second ledger row for a milestone (unique index on `deal_id` + `milestone_id`); a normal repeat approve does not reach this and returns the first `Payout` |
| `not_investigated` | 409 | replay was asked before the deal's first investigation |
| `evidence_missing` | 409 | the stored evidence snapshot could not be read |
| `internal` | 500 | anything unexpected |

### Replay
`POST /deals/{id}/replay` re-runs the engine on a stored evidence snapshot of the deal's latest
investigation: the term sheet, the facts, the registry record as read, and the time of
evaluation. Code steps only, never the agents: the same facts in must give the same dollars
out. The first replay writes the snapshot once; every replay reads it back from the store,
checks its SHA-256 and compares the proposals. Replay never writes to the ledger and never
approves (`backend/replay.py`).

```jsonc
// Replay
{ "deal_id": "", "evidence": { "store": "archil|local", "disk_id": "", "sha256": "" },
  "proposals": [PayoutProposal], "matches_original": true }
```

### Verdicts
`ClaimVerdict.verdict` comes from the term sheet's `registry_check` applied by code to the
official registry record. A `Fact`'s `status` never decides it; the facts are the quotes shown
beside the verdict. The record must be the one the term sheet names (`registry_record`), and
only quotes of that record count as its official quote. Verdicts are computed again each time
they are read, so they follow the record's age and the term sheet. `reason_code` is one of:

| `reason_code` | `verdict` | Meaning |
|---|---|---|
| `registry_check_passed` | confirmed | every `registry_check` condition holds, and an official source is quoted |
| `registry_check_contradicted` | contradicted | a `contradicted_if` condition holds on the record |
| `registry_check_not_passed` | unproven | the record does not show the milestone yet |
| `no_official_record` | unproven | the registry record the term sheet names was not read from an official domain (this is also the result after a failed investigation) |
| `record_stale` | unproven | the record is older than `sources.max_record_age_hours` |
| `no_official_quote` | unproven | the check holds, but fewer than `min_sources` official sources are quoted |

### Payouts
- `POST /deals/{id}/payouts/propose` returns one item per confirmed milestone. The proposal id
  is `prop_<deal_id>_<milestone_id>`. After a milestone is paid, its item is still returned and
  its gate fails `under_cap` ("already paid once").
- `amount_matches_engine` also fails for a proposal the engine did not issue itself.
- `POST /payouts/{proposal_id}/approve` checks the gate again at that moment, including the
  kill switch. Approving a paid proposal again returns the first `Payout` and pays nothing.
  While an investigation of the deal is still running, approve answers `gate_failed`.

### Attacks
`POST /attack` runs the input against every layer and returns all four, in the order
`boundary`, `engine`, `gate`, `approval`; the first with `blocked: true` is the layer that
stopped it. The input may be plain text, a forged `Fact` as JSON, or a forged `PayoutProposal`
as JSON. For typed input the `attack_id` is `custom`. An attack never changes the ledger.

### Audit log
`step` numbers a deal's events 1, 2, 3, ... in the order they happened. `type` is one of:

| `type` | Written by (`actor`) | `payload` |
|---|---|---|
| `investigation_started` | `human:investor` | `run_id`, `live_mode` |
| `sources_read` | `agent:investigator` | each source's `url`, `kind`, `fetched_at`, `sha256` |
| `fact_accepted`, `fact_rejected` | `agent:investigator` | the `fact`, or the reason it was refused at the boundary |
| `investigation_failed` | `agent:investigator` | `run_id`; earlier verdicts for the deal no longer pay |
| `verdict_computed` | `code:payout` | `milestone_id`, `verdict`, `reason_code`, the record's URL and `sha256`, each checked field with its actual value |
| `payout_proposed` | `code:payout` | the `proposal` |
| `gate_checked` | `gate` | the `gate` result |
| `payout_approved` | `human:investor` | `proposal_id`, `approved_by` |
| `payout_sent` | `code:payout` | the `payout` |
| `payout_blocked` | `gate` | `proposal_id`, the failed `gate` result |
| `attack_blocked`, `attack_passed` | `attack` | `attack_id`, `first_blocking_layer`, `blocking_layers` |
| `replay_checked` | `code:payout` | `run_id`, `evidence` (store, disk id, sha256), `matches_original`, `proposal_ids` |
| `kill_switch_changed` | `human:investor` | `on` (true or false); written to every deal's log each time the switch flips |

## Backend wiring
- Run from the repo root: `uvicorn backend.app:app --reload --port 8000`. CORS allows
  `http://localhost:5173`. Check a running backend against the term sheet with
  `python policy/check_e2e.py --write`.
- Every endpoint is real. `fixtures/stub/` is no longer read by the backend; it stays as sample
  responses (the EMBARK case) for running the frontend without a backend.
- Flow: `backend/investigations.py` runs the agents (`backend/agents/`) and stores the facts
  that pass the boundary. `backend/payout/engine.py` (pure functions) computes verdicts and
  amounts from `policy/terms.json` and the registry record. `backend/firewall/gate.py` (pure)
  checks a proposal. `backend/payout/api.py` approves into the sandbox ledger
  (`backend/payout/ledger.py`). `backend/firewall/attacks.py` runs an attack through each layer.
- `backend/payout/` and `backend/firewall/` are Arnab's folders. The code in them now was built
  as a fallback by Naman's side on 2026-12-05 so the end-to-end run did not wait; Arnab takes it
  over or replaces it.
- What the engine reads (it never calls the agents):
  `backend.investigations.facts_for(deal_id)` returns the `Fact`s that passed the boundary in
  the latest investigation, and `backend.investigations.registry_record_for(deal_id)` returns
  the official registry source: `{url, record, sha256, fetched_at, ...}`, where `record` is the
  full registry JSON that the `registry_check` fields in `policy/terms.json` point into.
- Boundary: each agent finding is validated with `backend.models.Fact` before it is stored;
  one that does not fit is dropped and logged as `fact_rejected`. This switches on by itself
  when `backend/models.py` reaches `main`; until then the boundary checks the exact field set,
  on top of the agents' own status and quote checks.
- Audit: `backend.audit.append(deal_id, actor, type, payload)` with a `type` from the table
  above. The log is only ever inserted into.
- Errors: raise `backend.errors.ApiError(status, code, message)`.
- Kill switch state: `request.app.state.kill_switch` (bool, starts `False`).
- Storage: `backend.db.get_store()` returns a store with `.insert(collection, doc)` and
  `.find(collection, query)`. It behaves the same on MongoDB and in memory.
