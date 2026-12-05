"""Run one investigation of the demo deal from the terminal: python -m backend.agents

Uses LIVE_MODE from the environment or .env (0 = saved data, 1 = live calls).
"""
import json
from pathlib import Path

from dotenv import load_dotenv

from backend.agents.clients import live_mode
from backend.agents.pipeline import run_investigation
from backend.agents.sources import load_terms

load_dotenv()
deal = json.loads((Path(__file__).resolve().parents[2] / "fixtures" / "demo_deal.json").read_text())
print(f"LIVE_MODE={'1' if live_mode() else '0'}  deal={deal['id']}\n")
result = run_investigation(
    deal, load_terms(deal["id"]),
    emit=lambda e: print(f"[{e['lane']:<12}] {e['level']:<5} {e['msg']}"))
print("\nFacts:")
for fact in result["facts"]:
    print(json.dumps(fact))
