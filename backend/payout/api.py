"""Verdicts, payout proposals and approval. The engine decides; the gate checks; a person approves."""
from __future__ import annotations

import threading
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend import audit, events, investigations
from backend.agents.sources import load_terms
from backend.db import get_store
from backend.errors import ApiError
from backend.firewall import gate
from backend.payout import engine, ledger

router = APIRouter()
_lock = threading.Lock()           # verdicts are computed once per investigation
_approval_lock = threading.Lock()  # a payout is sent once, however fast Approve is clicked


class ApproveBody(BaseModel):
    approved_by: str = Field(min_length=1, max_length=500)


def terms_for(deal_id: str) -> dict:
    terms = load_terms(deal_id)
    if terms is None:
        raise ApiError(409, "no_terms", f"There is no term sheet for deal {deal_id}.")
    return terms


def verdicts_for(deal_id: str, wait: bool = True) -> list[dict]:
    """The verdicts for the deal's latest investigation; [] before the first one."""
    if wait:
        investigations.wait(deal_id)
    elif events.running(deal_id):
        return []
    run = investigations.latest(deal_id)
    if run is None:
        return []
    with _lock:
        saved = get_store().find("verdicts", {"run_id": run["run_id"]})
        if saved:
            return saved[0]["verdicts"]
        verdict_list, details = engine.verdicts(
            terms_for(deal_id), investigations.registry_record_for(deal_id), run["facts"])
        get_store().insert("verdicts", {"run_id": run["run_id"], "deal_id": deal_id,
                                        "verdicts": verdict_list})
        for detail in details:
            audit.append(deal_id, "code:payout", "verdict_computed",
                         {"run_id": run["run_id"], **detail})
    return verdict_list


def proposals_with_gate(deal: dict, kill_switch: bool) -> list[dict]:
    terms = terms_for(deal["id"])
    verdict_list = verdicts_for(deal["id"])
    paid = ledger.sent(deal["id"])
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
    items = proposals_with_gate(deal, request.app.state.kill_switch)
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
            item = next((item for item in proposals_with_gate(deal, request.app.state.kill_switch)
                         if item["proposal"]["id"] == proposal_id), None)
            if item is None:
                continue
            proposal, result = item["proposal"], item["gate"]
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
            ledger.record(payout, deal["id"], proposal["milestone_id"])
            audit.append(deal["id"], "code:payout", "payout_sent", {"payout": payout})
            return payout
    raise ApiError(404, "not_found", f"No payout proposal with id {proposal_id}.")

