# Submission form answers (draft)

## Project name
Veritas

## What we built (under 150 words)
Veritas releases an investor's staged funding only when an official record proves the milestone. AI agents investigate: they search with You.com, read the trial registry and the company's release, and quote them, while a skeptic agent looks for evidence against each claim. Only typed facts, quoted word for word from their source, get past the firewall. Fixed code applies the deal's term sheet (`policy/terms.json`) to fields in the ClinicalTrials.gov record. It labels each milestone *confirmed*, *unproven* or *contradicted by the record*, and computes the exact release. A gate checks the amount, the payee on file, the cap and the kill switch. The investor approves, and a sandbox ledger pays once. Every step is in an append-only audit log. In the demo, a real trial record (EMBARK, NCT05096221) releases the enrollment tranche, and the primary-endpoint tranche stays locked. Judges can play a dishonest seller on the attack screen.

## Track
Agentic Payments

## Tools used (only what is in the code on main)
- **Gemini** (`gemini-3.5-flash-lite`, Generative Language API `generateContent`): the extractors and the skeptic read each source and return a milestone, a status and a quote as JSON. Code checks the quote against the source and fills in everything else. The model never sets a verdict, an amount or a payee.
- **You.com Search API** (`ydc-index.io/v1/search`): the investigator agent finds the trial registry record and the company's announcements.
- **MongoDB** (`pymongo`): stores the append-only audit log and deal data. The app falls back to an in-memory store if `MONGODB_URI` is not set. Run on MongoDB Atlas on 2026-12-05: the demo backend reports `store: mongo` and the audit log survives a backend restart.
- **Archil** (Python SDK `archil`): stores the evidence snapshot behind a replay on an Archil disk. Replay reads it back, checks its SHA-256 against the hash recorded when it was written, and re-runs the payout engine: same facts, same dollars. Without Archil settings, it uses a local folder. Run against a real Archil disk on 2026-12-05: replay answered from the Archil store with the same SHA-256 on a second replay.
- **Coder** (a workspace on the event's hosted Coder deployment, shared with teammates): the project is developed and run there. Coder Agents in the workspace set up the environment and tests and wrote the dev-server proxy that makes the app work through Coder's port forwarding (`frontend/vite.config.ts`) and the reproduce steps (`docs/REPRODUCE.md`); both were reviewed and merged from branch `coder`. The running app is shared from the workspace on port 5173.
- **ClinicalTrials.gov API v2:** the official registry record that the term sheet's checks read.
- **FastAPI + Python:** the backend (agents, firewall boundary, payout engine, gate, sandbox ledger).
- **React + Vite:** the frontend; the attack screen uses three.js (`@react-three/fiber`) and `motion`.
- **Saved responses (`LIVE_MODE=0`):** the demo replays recorded responses from these same services, so a network outage can't change the result. `LIVE_MODE=1` makes the calls live.

## Links
- Repo: https://github.com/Namantyagi2727/veritas
- Demo video: [VIDEO LINK]
- Live site / screenshot: [optional]

## Team
| Name | Email |
|---|---|
| | |
| | |
| | |
| | |

## Note
Sandbox only. Not an offer or solicitation of securities. Veritas is not a broker-dealer, escrow agent or investment adviser, and nothing here is legal or investment advice.
