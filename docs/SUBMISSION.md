# Submission form answers (draft)

## Project name
Veritas

## What we built (under 150 words)
Veritas releases an investor's staged funding only when an official record proves the milestone. AI agents investigate: they search with You.com, read the trial registry and the company's release, and quote them, while a skeptic agent looks for evidence against each claim. Only typed facts, quoted word for word from their source, get past the firewall. Fixed code applies the deal's term sheet (`policy/terms.json`) to fields in the ClinicalTrials.gov record. It labels each milestone *confirmed*, *unproven* or *contradicted by the record*, and computes the exact release. A gate checks the amount, the payee on file, the cap and the kill switch. The investor approves, and a sandbox ledger pays once. Each check and payout step goes into an insert-only audit log. In the demo, a real trial record (EMBARK, NCT05096221) releases the enrollment tranche, and the primary-endpoint tranche stays locked. Judges can play a dishonest seller on the attack screen.

## Track
Agentic Payments

## Tools used (only what is in the code on main)
What each sponsor tool gave us that a generic one would not (each line describes the code on `main` today):
- **MongoDB Atlas** (`pymongo`): Each check is stored as one document: the full ClinicalTrials.gov record as fetched (nested JSON), the facts quoted from it, and each source's SHA-256. The payout engine reads its verdict fields straight from that stored document, so the evidence behind a payout is one record, not rows joined across tables. Verdicts, the sandbox ledger, the audit log and the hash of each evidence snapshot live in the same Atlas cluster and survive a backend restart. Atlas itself refuses a second ledger row for the same milestone (a unique index on `deal_id` and `milestone_id`), so even two servers racing can't pay twice; a repeat approve returns the first payout. Atlas also validates every ledger and audit document (a `$jsonSchema` validator on required fields and types), so a malformed row is refused by the database. Insert-only is still enforced by our code, not by the database. Without `MONGODB_URI` the app uses an in-memory store.
- **You.com Search API** (`ydc-index.io/v1/search`): The official-sources search is restricted with `include_domains` to the same allow-list of registry and regulator domains the code uses to classify a source as official. The company's own announcement, the document the skeptic sets against the record, is found by You.com search, not from an address we typed in. The registry record itself is fetched directly from the address named in the term sheet. That is on purpose: a search result can add context, but it can never be the thing that releases money. On screen, the Investigator card lists each search hit's domain as "official" or "lead only" and says the search is limited to official domains for proof.
- **Gemini** (Google DeepMind): Three model calls per check (`gemini-3.5-flash-lite`, temperature 0, JSON output with a response schema that lists the only milestone ids, statuses and document ids an answer may use) take about 2 seconds in our runs, which is what lets a full check run inside a 3-minute demo. We built the system so the model is low-stakes: its status never decides a verdict, its quote of the registry must be a whole line of the fetched record, and code fills in the source. A wrong answer can only keep money locked, never release it.
- **Archil** (Python SDK `archil`): The evidence snapshot (term sheet, accepted facts, the registry record as read, the evaluation time and the proposals) is written once to an Archil disk, outside the app's database. Its SHA-256 is kept in MongoDB. Replay reads the bytes back from the disk, checks them against that hash, and re-runs the payout engine. Evidence and its fingerprint sit in two different systems, so changing one without the other shows. The snapshot is written at the first replay. Without `ARCHIL_*` settings a local folder is used.
- **Coder:** The app runs in a hosted Coder workspace and is shared through Coder's port sharing, which is why a judge can open it without cloning. Coder Agents in that workspace wrote the dev-server proxy that puts frontend and backend behind one origin (`frontend/vite.config.ts`) and the reproduce steps (`docs/REPRODUCE.md`), merged from branch `coder` after human review. They also wrote the unique index that makes Atlas refuse a second payout row, with its tests, merged from branch `coder-2` after review. API keys live in Coder Secrets and reach the workspace as environment variables; no key is in our public repo or in a file in the workspace.

Also used:
- **ClinicalTrials.gov API v2:** the official registry record that the term sheet's checks read.
- **FastAPI + Python:** the backend (agents, firewall boundary, payout engine, gate, sandbox ledger).
- **React + Vite:** the frontend; the attack screen uses three.js (`@react-three/fiber`) and `motion`.
- **Saved responses (`LIVE_MODE=0`):** the demo replays recorded responses from these same services, so a network outage can't change the result. `LIVE_MODE=1` makes the calls live.

## Links
- Repo: https://github.com/Namantyagi2727/veritas
- Demo video: https://www.youtube.com/watch?v=vJyDN4oHYDk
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
