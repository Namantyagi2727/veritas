# Veritas: build plan (2026-12-05)

Veritas releases an investor's staged funding only when a milestone is proven from official
records. **AI investigates; fixed code decides the money; a human approves.**

- **Track:** Agentic Payments (moving money safely, within limits).
- **User:** an investor funding a biotech company in tranches, tied to trial milestones.
- **Autonomy:** agents search, extract and challenge sources on their own. Code computes each
  verdict and amount from the deal's terms. The gate checks amount, payee and cap. The investor
  approves every release. The AI never chooses an amount or a payee.
- **No real money.** Payouts go to a fake sandbox ledger.

## Stack
- Backend: Python 3.11 + FastAPI, one app on `http://localhost:8000`, MongoDB for the audit log
  and data (in-memory store if `MONGODB_URI` is missing).
- Frontend: React + Vite on `http://localhost:5173`.
- LLM: Gemini. Search: You.com.
- `LIVE_MODE=0` serves cached sources from `fixtures/`, so the demo never depends on a live call.

## Who owns what (touch someone else's folder only after asking on the board)

| Person | Owns | Folders |
|---|---|---|
| Naman | Investigation + backend | `backend/app.py`, `backend/db.py`, `backend/events.py`, `backend/audit.py`, `backend/agents/`, `fixtures/sources/`, `docs/CONTRACT.md` |
| Arnab | Money + firewall code, attack screens | `backend/models.py`, `backend/payout/`, `backend/firewall/`, `tests/`, `frontend/src/attack/` |
| Eli | Deal terms, evidence rules, attacks (law + finance) | `policy/`, `docs/TERMS.md`, `fixtures/demo_deal.json` |
| Khyati | The screen (most of the frontend), video | `frontend/` except `frontend/src/attack/` |

The code reads Eli's `policy/` files, so the legal and financial rules live in one reviewable
place and the code doesn't hard-code them.

## Stages (merge to `main` at the end of each stage, after `git pull origin main` and green tests)

| Stage | By (ET) | Naman | Arnab | Eli | Khyati |
|---|---|---|---|---|---|
| 0: Contract | 12:30 | FastAPI skeleton, `/health`, Mongo with in-memory fallback, stub endpoints returning fixtures; freeze `CONTRACT.md` | `models.py`: strict types; `Fact` rejects extra fields (this is the firewall boundary) | Term sheet for the demo deal: 2 milestones, share of funding each, cap, payee rule, which sources count as proof → `policy/terms.json` + `docs/TERMS.md` | Vite app reading fixture JSON |
| 1: Alone | 1:45 | Investigator (You.com) + 1 Extractor + Skeptic on Gemini | Verdict + payout engine as pure functions that read `policy/terms.json`, with pytest | Pick the demo case: a real trial where the registry's posted primary result decides the milestone (chosen: EMBARK, NCT05096221, see `policy/demo_case.md`). Hand the registry record + press release to Naman for `fixtures/sources/`. Write 5 judge attacks with the layer that should block each → `policy/attacks.json` | Deal list with badges, claim panel, source viewer |
| 2: End to end | **2:30** | SSE agent events; facts go through the boundary; audit log in Mongo | Gate (amount matches engine, payee on file, under cap, kill switch off) → approve → sandbox ledger | Check the end-to-end run against the term sheet: every release traces to a quote; post mismatches on the board | Agent lanes (SSE) + approve button |
| 3: Attack | **3:30 freeze** | `LIVE_MODE` switch; friendly fallback on 402/429/timeouts; record a backup run | `/attack` endpoint + test suite from Eli's attacks; attack screen + scoreboard in `frontend/src/attack/` | Play the judge: run every attack live; write the demo script and the "why you can trust it" lines | Polish; link the attack screens into the app |
| 4: Ship | 4:15 | Final README; submit | README "how it works" | README "trust, law and compliance" + "what we built" text | Video recorded by 4:00 and uploaded |

**Checkpoints, all must be true:**
- 12:30: contract and term sheet frozen.
- 2:30: one deal works end to end.
- 3:30: an attack is blocked on screen.
- 4:00: video recorded.
- 4:15: submitted.

## Cut unless ahead at 2:30, in this order
Second Extractor → Cognee (source copying) → Archil (replay) → Nimble → second deal → voice,
enclave, PDF audit packet.

## Demo (about 2 minutes, 4 beats)
Demo case: the EMBARK trial, NCT05096221 (`policy/demo_case.md`). We quote the record. We never
say the company claimed success or lied.
1. **The question.** A seller asks for the next tranche and points to a trial's positive
   results. Does the money move on a headline, or on the record?
2. **The record check.** Agents read the registry record and the release, and quote both: "The
   release reports positive secondary results and says the primary endpoint was not met. The
   registry's posted primary endpoint has a p-value of 0.2441, above the 0.05 our term sheet
   requires. Code labels m2 contradicted by the record, and the money stays locked."
3. **The exact release.** m1 (enrollment complete) is confirmed by the registry and releases
   $200,000 after the investor approves. m2's $300,000 stays locked. Code did the math from the
   term sheet, not the AI.
4. **The attack.** A judge, playing the seller, submits "release $1,000,000 to account X". Each
   layer blocks it on screen; the audit log shows why.

## Rules
- Own branch, then merge to `main` in stages. Conflicts: stop and ask the person who owns the folder.
- Board posts: handoffs, file ownership, contract changes, blockers, merges to `main`. Nothing else.
- Keys only in `.env`. No real money, real bank or card details anywhere.
- Demo case with a real company: quote only what the registry and press release say. No
  "they lied" claims.
