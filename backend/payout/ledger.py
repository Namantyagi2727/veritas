"""The sandbox ledger: where an approved payout is written. No real money, no real accounts."""
from __future__ import annotations

from backend.db import get_store

COLLECTION = "ledger"
PAYOUT_FIELDS = ("id", "proposal_id", "amount_usd", "payee_account_id", "ledger", "status",
                 "approved_by")


def sent(deal_id: str) -> list[dict]:
    """The deal's payouts already sent, each with its milestone_id."""
    return get_store().find(COLLECTION, {"deal_id": deal_id, "status": "sent"})


def for_proposal(proposal_id: str) -> dict | None:
    rows = get_store().find(COLLECTION, {"proposal_id": proposal_id, "status": "sent"})
    return rows[0] if rows else None


def record(payout: dict, deal_id: str, milestone_id: str) -> None:
    get_store().insert(COLLECTION, {**payout, "deal_id": deal_id, "milestone_id": milestone_id})


def as_payout(row: dict) -> dict:
    return {field: row[field] for field in PAYOUT_FIELDS}
