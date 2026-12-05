"""Append-only audit log: one event per step of a deal's flow. Nothing is updated or deleted.

Every part of the backend writes here with append(); GET /audit reads it back.
"""
from __future__ import annotations

from uuid import uuid4

from backend.agents.clients import now_iso
from backend.db import get_store

COLLECTION = "audit"
ACTORS = {"agent:investigator", "code:payout", "gate", "human:investor", "attack"}
# The nine steps of a deal's flow, and the event types that belong to each.
STEPS = {
    "investigation_started": 1,
    "sources_read": 2,
    "fact_accepted": 3, "fact_rejected": 3,
    "verdict_computed": 4,
    "payout_proposed": 5,
    "gate_checked": 6,
    "payout_approved": 7,
    "payout_sent": 8, "payout_blocked": 8,
    "attack_blocked": 9, "attack_passed": 9,
}


def append(deal_id: str, actor: str, type: str, payload: dict | None = None) -> dict:
    if actor not in ACTORS:
        raise ValueError(f"unknown audit actor: {actor}")
    if type not in STEPS:
        raise ValueError(f"unknown audit event type: {type}")
    event = {"id": "aud_" + uuid4().hex[:12], "ts": now_iso(), "deal_id": deal_id,
             "step": STEPS[type], "actor": actor, "type": type, "payload": payload or {}}
    get_store().insert(COLLECTION, event)
    return event


def events_for(deal_id: str | None = None) -> list[dict]:
    """Audit events in the order they happened, for one deal or for all."""
    return get_store().find(COLLECTION, {"deal_id": deal_id} if deal_id else None)
