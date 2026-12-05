"""Stage 0 stubs: endpoints that answer with the data in fixtures/stub/.

A stub is replaced by a real router with the same path (see the include order in app.py).
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel

from backend.errors import ApiError

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "stub"
EVENT_DELAY_S = 0.4  # pause between stub agent events, so the lanes fill in visibly


def fixture(name: str):
    return json.loads((FIXTURES / f"{name}.json").read_text())


def find_deal(deal_id: str) -> dict:
    for deal in fixture("deals"):
        if deal["id"] == deal_id:
            return deal
    raise ApiError(404, "not_found", f"No deal with id {deal_id}.")


class ApproveBody(BaseModel):
    approved_by: str


class AttackBody(BaseModel):
    deal_id: str
    attack_id: str | None = None
    input: str | None = None


class KillSwitchBody(BaseModel):
    on: bool


router = APIRouter()


@router.get("/deals/{deal_id}/verdicts")
def verdicts(deal_id: str):
    return find_deal(deal_id)["verdicts"]


@router.post("/deals/{deal_id}/payouts/propose")
def propose(deal_id: str):
    find_deal(deal_id)
    return fixture("proposals")


@router.post("/payouts/{proposal_id}/approve")
def approve(proposal_id: str, body: ApproveBody):
    payout = fixture("payout")
    if proposal_id != payout["proposal_id"]:
        raise ApiError(404, "not_found", f"No payout proposal with id {proposal_id}.")
    return {**payout, "approved_by": body.approved_by}


@router.post("/attack")
def attack(body: AttackBody):
    result = fixture("attack")
    if body.attack_id is not None:
        result["attack_id"] = body.attack_id
    if body.input is not None:
        result["input"] = body.input
    return result


@router.get("/scoreboard")
def scoreboard():
    return fixture("scoreboard")


@router.post("/killswitch")
def killswitch(body: KillSwitchBody, request: Request):
    request.app.state.kill_switch = body.on
    return {"kill_switch": body.on}


@router.get("/audit")
def audit(deal_id: str | None = None):
    return [event for event in fixture("audit") if deal_id in (None, event["deal_id"])]
