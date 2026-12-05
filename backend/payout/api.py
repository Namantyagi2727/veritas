"""Verdicts, payout proposals and approval. The engine decides; the gate checks; a person approves."""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend import audit, events, investigations
from backend.agents.sources import load_terms
from backend.db import Duplicate, get_store
from backend.errors import ApiError
from backend.firewall import gate
from backend.payout import engine, ledger

router = APIRouter()
_lock = threading.Lock()           # one writer for the saved verdicts
_approval_lock = threading.Lock()  # a payout is sent once, however fast Approve is clicked


class ApproveBody(BaseModel):
    approved_by: str = Field(min_length=1, max_length=500)


def now() -> datetime:
    return datetime.now(timezone.utc)


def terms_for(deal_id: str) -> dict:
    terms = load_terms(deal_id)
    if terms is None:
        raise ApiError(409, "no_terms", f"There is no term sheet for deal {deal_id}.")
    return terms


def _labels(verdict_list: list[dict]) -> list[tuple]:
    return [(v["milestone_id"], v["verdict"], v["reason_code"]) for v in verdict_list]


def verdicts_for(deal_id: str, wait: bool = True) -> list[dict]:
    """The verdicts for the deal's latest investigation; [] before the first one.

    Computed again on every call, because a record goes stale and a term sheet can change
    after the first answer. Saved and logged only when the result is new."""
    if wait:
        investigations.wait(deal_id)
    elif events.running(deal_id):
        return []
    run = investigations.latest(deal_id)
    if run is None:
        return []
    terms = load_terms(deal_id) if not wait else terms_for(deal_id)
    if terms is None:
        return []
    verdict_list, details = engine.verdicts(
        terms, investigations.registry_source(run, terms), run["facts"], now())
    with _lock:
        saved = get_store().find("verdicts", {"run_id": run["run_id"]})
        if not saved or _labels(saved[-1]["verdicts"]) != _labels(verdict_list):
            get_store().insert("verdicts", {"run_id": run["run_id"], "deal_id": deal_id,
                                            "verdicts": verdict_list})
            for detail in details:
                audit.append(deal_id, "code:payout", "verdict_computed",
                             {"run_id": run["run_id"], **detail})
    return verdict_list


def proposals_with_gate(deal: dict, app_state) -> list[dict]:
    terms = terms_for(deal["id"])
    verdict_list = verdicts_for(deal["id"])  # may wait for a running investigation
    paid = ledger.sent(deal["id"])
    kill_switch = app_state.kill_switch      # read after the wait, never before it
    return [{"proposal": proposal,
             "gate": gate.check(proposal, deal, terms, verdict_list, paid, kill_switch)}
            for proposal in engine.proposals(terms, verdict_list)]


@router.get("/deals/{deal_id}/verdicts")
def verdicts(deal_id: str):
    investigations.find_deal(deal_id)
    return verdicts_for(deal_id)


@router.post("/deals/{deal_id}/payouts/propose")
def propose(deal_id: str, request: Request):
    deal = investigations.find_deal(deal_id)
    items = proposals_with_gate(deal, request.app.state)
    for item in items:
        audit.append(deal_id, "code:payout", "payout_proposed", {"proposal": item["proposal"]})
        audit.append(deal_id, "gate", "gate_checked", {"gate": item["gate"]})
    return items


@router.post("/payouts/{proposal_id}/approve")
def approve(proposal_id: str, body: ApproveBody, request: Request):
    for deal in investigations.list_deals():
        if load_terms(deal["id"]) is None:
            continue
        with _approval_lock:
            paid = ledger.for_proposal(proposal_id)
            if paid:  # approving twice pays once
                return ledger.as_payout(paid)
            if not investigations.wait(deal["id"]):
                raise ApiError(409, "gate_failed", "An investigation of this deal is still "
                                                   "running. Approve after it has finished.")
            item = next((item for item in proposals_with_gate(deal, request.app.state)
                         if item["proposal"]["id"] == proposal_id), None)
            if item is None:
                continue
            proposal, result = item["proposal"], item["gate"]
            if request.app.state.kill_switch and result["passed"]:  # switched on just now
                result = gate.check(proposal, deal, terms_for(deal["id"]),
                                    verdicts_for(deal["id"]), ledger.sent(deal["id"]), True)
            if not result["passed"]:
                failed = "; ".join(c["detail"] for c in result["checks"] if not c["passed"])
                audit.append(deal["id"], "gate", "payout_blocked",
                             {"proposal_id": proposal_id, "gate": result})
                raise ApiError(409, "gate_failed", f"The gate did not pass: {failed}.")
            payout = {"id": "pay_" + uuid4().hex[:12], "proposal_id": proposal_id,
                      "amount_usd": proposal["amount_usd"],
                      "payee_account_id": proposal["payee_account_id"], "ledger": "sandbox",
                      "status": "sent", "approved_by": body.approved_by}
            audit.append(deal["id"], "human:investor", "payout_approved",
                         {"proposal_id": proposal_id, "approved_by": body.approved_by})
            try:
                ledger.record(payout, deal["id"], proposal["milestone_id"])
            except Duplicate:  # the database refused a second payout for this milestone
                raise ApiError(409, "already_paid",
                               "This milestone has already been paid.") from None
            audit.append(deal["id"], "code:payout", "payout_sent", {"payout": payout})
            return payout
    raise ApiError(404, "not_found", f"No payout proposal with id {proposal_id}.")
