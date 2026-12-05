# Veritas contract

**Owner: Naman.** Change this file only after posting the change on the board. Draft
2026-12-05; frozen at 12:30 PM ET.

## Env var names (values only in `.env`)
| Name | Used by | Notes |
|---|---|---|
| `GEMINI_API_KEY` | agents | |
| `YOU_API_KEY` | agents | You.com search |
| `MONGODB_URI` | db | |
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

// Milestone
{ "id": "m1", "description": "", "claim_text": "", "share_pct": 50 }

// Fact: the ONLY thing agents output past the firewall
{ "deal_id": "", "milestone_id": "", "status": "met|not_met|unknown",
  "quote": "", "source_url": "",
  "source_kind": "official_registry|regulator|company_pr|secondary",
  "extractor": "A|B|skeptic", "fetched_at": "ISO-8601" }

// ClaimVerdict: computed by code (payout engine)
{ "milestone_id": "", "verdict": "confirmed|unproven|false",
  "facts": [Fact], "reason_code": "" }

// PayoutProposal: computed by code
{ "id": "", "deal_id": "", "milestone_id": "", "amount_usd": 0,
  "payee_account_id": "", "computed_by": "payout-engine@v1" }

// GateResult
{ "proposal_id": "", "passed": true,
  "checks": [{ "name": "amount_matches_engine|payee_on_file|under_cap|kill_switch_off",
               "passed": true, "detail": "" }] }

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
| Method + path | Owner | Returns |
|---|---|---|
| `GET /health` | Naman | `{ok, live_mode, kill_switch}` |
| `GET /deals`, `GET /deals/{id}` | Naman | `Deal` (+ verdicts) |
| `POST /deals/{id}/investigate` | Naman | starts agents; `{started: true}` |
| `GET /deals/{id}/events` | Naman | SSE of `AgentEvent` |
| `GET /deals/{id}/verdicts` | Arnab | `[ClaimVerdict]` |
| `POST /deals/{id}/payouts/propose` | Arnab | `[PayoutProposal]` + `GateResult` each |
| `POST /payouts/{id}/approve` | Arnab | `Payout` (only if gate passed) |
| `POST /attack` | Eli | `AttackResult` |
| `GET /scoreboard` | Eli | `{attacks, blocked, by_layer}` |
| `POST /killswitch` | Eli | `{kill_switch: bool}` |
| `GET /audit?deal_id=` | Eli | `[AuditEvent]` |

Errors: `{ "error": { "code": "", "message": "" } }`. The frontend never shows a raw error.
