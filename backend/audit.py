"""Append-only audit log. Nothing is updated or deleted.

Every part of the backend writes here with append(); GET /audit reads it back. `step` numbers a
deal's events 1, 2, 3, ... in the order they happened; `type` says which part of the flow.
"""
from __future__ import annotations

import threading
from uuid import uuid4

from backend.agents.clients import now_iso
from backend.db import get_store

COLLECTION = "audit"
ACTORS = {"agent:investigator", "code:payout", "gate", "human:investor", "attack"}
TYPES = {
    "investigation_started", "sources_read", "fact_accepted", "fact_rejected",  # the agents
    "investigation_failed",
    "verdict_computed", "payout_proposed",                                      # the engine
    "gate_checked",                                                             # the gate
    "payout_approved", "payout_sent", "payout_blocked",                         # approval, ledger
    "attack_blocked", "attack_passed",                                          # attacks
    "kill_switch_changed",                                                      # the kill switch
    "replay_checked",                                                           # replay (stretch)
}
_lock = threading.Lock()


def append(deal_id: str, actor: str, type: str, payload: dict | None = None) -> dict:
    if actor not in ACTORS:
        raise ValueError(f"unknown audit actor: {actor}")
    if type not in TYPES:
        raise ValueError(f"unknown audit event type: {type}")
    with _lock:  # one writer at a time, so step numbers never repeat
        step = len(get_store().find(COLLECTION, {"deal_id": deal_id})) + 1
        event = {"id": "aud_" + uuid4().hex[:12], "ts": now_iso(), "deal_id": deal_id,
                 "step": step, "actor": actor, "type": type, "payload": payload or {}}
        get_store().insert(COLLECTION, event)
    return event


def events_for(deal_id: str | None = None) -> list[dict]:
    """Audit events in the order they happened, for one deal or for all."""
    return get_store().find(COLLECTION, {"deal_id": deal_id} if deal_id else None)
