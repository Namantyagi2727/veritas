"""Run one investigation from the terminal: python -m backend.agents [deal_id]

Uses LIVE_MODE from the environment or .env (0 = saved data, 1 = live calls).
"""
import json
import sys

from dotenv import load_dotenv

from backend import stubs
from backend.agents.clients import live_mode
from backend.agents.pipeline import run_investigation

load_dotenv()
deal = stubs.find_deal(sys.argv[1] if len(sys.argv) > 1 else "deal_001")
print(f"LIVE_MODE={'1' if live_mode() else '0'}  deal={deal['id']}\n")
result = run_investigation(
    deal, emit=lambda e: print(f"[{e['lane']:<12}] {e['level']:<5} {e['msg']}"))
print("\nFacts:")
for fact in result["facts"]:
    print(json.dumps(fact))
