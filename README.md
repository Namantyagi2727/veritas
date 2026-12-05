# Veritas

Staged funding that is released only when a milestone is proven from official records.
Agents investigate; fixed code decides the money; the investor approves. No real money:
payouts go to a sandbox ledger.

Built at the Agentic Finance Hack (2026-12-05). Plan: [docs/PLAN.md](docs/PLAN.md).
Contract: [docs/CONTRACT.md](docs/CONTRACT.md).

## Run the backend

Python 3.11 or newer. No keys are needed: without `MONGODB_URI` the API uses an in-memory store,
and every endpoint answers with stub data from `fixtures/stub/` until it is built.

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app:app --reload --port 8000   # then open http://localhost:8000/health
python -m pytest -q
```
