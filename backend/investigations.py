"""Runs the agents for a deal and keeps what they found.

Only facts that pass the boundary (backend.models.Fact) are kept. Every run is inserted as a
new record, so earlier runs stay as they were. The payout engine reads facts_for() and
registry_record_for(); it never talks to the agents.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from uuid import uuid4

from backend import audit, events
from backend.agents.clients import live_mode, now_iso
from backend.agents.pipeline import run_investigation
from backend.agents.sources import load_terms
from backend.db import get_store
from backend.errors import ApiError

log = logging.getLogger("veritas.investigations")

DEMO_DEAL = Path(__file__).resolve().parent.parent / "fixtures" / "demo_deal.json"
COLLECTION = "investigations"
WAIT_S = 90  # how long a request waits for a running investigation
LANE_OF = {"A": "extractor_a", "B": "extractor_b", "skeptic": "skeptic"}
FACT_FIELDS = {"deal_id", "milestone_id", "status", "quote", "source_url", "source_kind",
               "extractor", "fetched_at"}

try:  # Arnab's strict model is the boundary; until it is on main, agents/facts.py's check stands
    from backend.models import Fact as FactModel
except ImportError:
    FactModel = None


def list_deals() -> list[dict]:
    return [json.loads(DEMO_DEAL.read_text())]


def find_deal(deal_id: str) -> dict:
    for deal in list_deals():
        if deal["id"] == deal_id:
            return deal
    raise ApiError(404, "not_found", f"No deal with id {deal_id}.")


def boundary_error(fact: dict) -> str | None:
    """Why a fact may not cross the boundary, or None when it may."""
    if not isinstance(fact, dict):
        return "not a Fact"
    if FactModel is None:
        odd = sorted(set(fact) ^ FACT_FIELDS)
        return f"fields do not match the Fact shape: {', '.join(odd)}" if odd else None
    try:
        FactModel.model_validate(fact)
    except ValueError as exc:  # pydantic's ValidationError is a ValueError
        errors = getattr(exc, "errors", lambda: [])()
        return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['type']}" for e in errors) or "invalid"
    return None


def start(deal: dict) -> threading.Thread | None:
    """Start an investigation in the background. None when one is already running."""
    if events.running(deal["id"]):
        return None
    run = events.start(deal["id"])
    thread = threading.Thread(target=_investigate, args=(deal, run), daemon=True)
    thread.start()
    return thread


def _investigate(deal: dict, run: events.Run) -> None:
    deal_id, run_id = deal["id"], "run_" + uuid4().hex[:12]
    try:
        started_at = now_iso()
        audit.append(deal_id, "human:investor", "investigation_started",
                     {"run_id": run_id, "live_mode": live_mode()})
        result = run_investigation(deal, load_terms(deal_id), emit=run.publish)
        audit.append(deal_id, "agent:investigator", "sources_read", {"run_id": run_id, "sources": [
            {key: source[key] for key in ("id", "url", "kind", "fetched_at", "sha256")}
            for source in result["sources"]]})

        facts = []
        for fact in result["facts"]:
            error = boundary_error(fact)
            if error:
                audit.append(deal_id, "agent:investigator", "fact_rejected",
                             {"run_id": run_id, "reason": error, "fields": sorted(fact)})
                run.publish({"ts": now_iso(), "deal_id": deal_id,
                             "lane": LANE_OF.get(fact.get("extractor"), "extractor_a"),
                             "level": "block",
                             "msg": "Blocked at the boundary: a finding did not fit the Fact shape."})
                continue
            facts.append(fact)
            audit.append(deal_id, "agent:investigator", "fact_accepted",
                         {"run_id": run_id, "fact": fact})

        get_store().insert(COLLECTION, {"run_id": run_id, "deal_id": deal_id,
                                        "started_at": started_at, "finished_at": now_iso(),
                                        "facts": facts, "sources": result["sources"]})
    except Exception:
        log.exception("Investigation %s for %s stopped", run_id, deal_id)
        run.publish({"ts": now_iso(), "deal_id": deal_id, "lane": "investigator",
                     "level": "block", "msg": "The investigation stopped on an internal error."})
        # A failed run still becomes the latest one: what an earlier run confirmed is locked
        # until a new investigation succeeds.
        get_store().insert(COLLECTION, {"run_id": run_id, "deal_id": deal_id, "failed": True,
                                        "started_at": now_iso(), "finished_at": now_iso(),
                                        "facts": [], "sources": []})
        audit.append(deal_id, "agent:investigator", "investigation_failed", {"run_id": run_id})
    finally:
        run.finished.set()


def wait(deal_id: str) -> bool:
    """Block until the deal's running investigation, if any, has finished.
    False when it is still running after WAIT_S seconds."""
    run = events.current(deal_id)
    return run is None or run.finished.wait(WAIT_S)


def latest(deal_id: str) -> dict | None:
    """The most recent finished investigation of a deal: {run_id, facts, sources, ...}."""
    runs = get_store().find(COLLECTION, {"deal_id": deal_id})
    return runs[-1] if runs else None


def facts_for(deal_id: str) -> list[dict]:
    """The Facts that passed the boundary in the latest investigation ([] before the first)."""
    run = latest(deal_id)
    return run["facts"] if run else []


def registry_source(run: dict | None, terms: dict | None) -> dict | None:
    """The registry record the term sheet names, as one investigation read it:
    {url, record (full registry JSON), sha256, fetched_at, ...}. None when that run did not
    read it. Another trial's record, even from the same registry, is never returned."""
    wanted = ((terms or {}).get("registry_record") or {}).get("api")
    for source in (run or {}).get("sources", []):
        if wanted and source["url"] == wanted and source.get("record"):
            return source
    return None


def registry_record_for(deal_id: str) -> dict | None:
    """registry_source() for the deal's latest investigation and its term sheet."""
    return registry_source(latest(deal_id), load_terms(deal_id))
