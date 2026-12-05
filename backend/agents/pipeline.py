"""One investigation: Investigator -> Extractor A -> Skeptic. Returns facts, sources and events.

The agents only produce Facts. Verdicts and amounts are computed elsewhere, by fixed code.
"""
from __future__ import annotations

from dataclasses import asdict

from backend.agents import extractor, investigator, skeptic
from backend.agents.clients import Clients, now_iso


def run_investigation(deal: dict, terms: dict | None = None, emit=None,
                      clients: Clients | None = None) -> dict:
    """`terms` is the deal's term sheet (policy/terms.json), if it has one.
    `emit`, if given, is called with each AgentEvent as it happens (for the live stream)."""
    events = []

    def record(lane: str, level: str, msg: str) -> None:
        event = {"ts": now_iso(), "deal_id": deal["id"], "lane": lane, "level": level, "msg": msg}
        events.append(event)
        if emit:
            emit(event)

    def on_fallback(kind: str, key: str, reason: str) -> None:
        if kind == "llm":
            lane, what = (skeptic.LANE if key == "skeptic" else extractor.LANE), "model call"
        else:
            lane, what = investigator.LANE, "search" if kind == "search" else "page fetch"
        record(lane, "warn", f"Live {what} failed ({reason}); using the saved copy.")

    clients = clients or Clients(deal["id"])
    clients.on_fallback = on_fallback

    sources = investigator.find_sources(deal, terms, clients, record)
    facts = extractor.extract(deal, terms, sources, clients, record)
    facts += skeptic.challenge(deal, terms, sources, facts, clients, record)
    return {"facts": facts, "sources": [asdict(source) for source in sources], "events": events}
