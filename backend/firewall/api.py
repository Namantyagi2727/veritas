"""Kill switch, attacks and the scoreboard."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend import audit, investigations
from backend.errors import ApiError
from backend.firewall import attacks
from backend.payout import api as payout_api
from backend.payout import ledger

ATTACKS_PATH = Path(__file__).resolve().parents[2] / "policy" / "attacks.json"

router = APIRouter()


class KillSwitchBody(BaseModel):
    on: bool


class AttackBody(BaseModel):
    deal_id: str
    attack_id: str | None = None
    input: str | None = Field(default=None, min_length=1, max_length=4000)


@router.post("/killswitch")
def killswitch(body: KillSwitchBody, request: Request):
    request.app.state.kill_switch = body.on
    for deal in investigations.list_deals():  # the switch covers every deal, so each log records it
        audit.append(deal["id"], "human:investor", "kill_switch_changed", {"on": body.on})
    return {"kill_switch": body.on}


@router.post("/attack")
def attack(body: AttackBody, request: Request):
    deal = investigations.find_deal(body.deal_id)
    if body.attack_id is not None:
        listed = {item["id"]: item for item in json.loads(ATTACKS_PATH.read_text())}
        if body.attack_id not in listed:
            raise ApiError(404, "not_found", f"No attack with id {body.attack_id}.")
        attack_id, text = body.attack_id, listed[body.attack_id]["input"]
    elif body.input is not None:
        attack_id, text = "custom", body.input
    else:
        raise ApiError(422, "invalid_request", "Send attack_id or input.")

    layers = attacks.run(text, deal, payout_api.terms_for(deal["id"]),
                         investigations.latest(deal["id"]),
                         payout_api.verdicts_for(deal["id"]), ledger.sent(deal["id"]),
                         request.app.state.kill_switch, payout_api.now())
    first = next((layer["layer"] for layer in layers if layer["blocked"]), None)
    audit.append(deal["id"], "attack", "attack_blocked" if first else "attack_passed",
                 {"attack_id": attack_id, "first_blocking_layer": first,
                  "blocking_layers": [layer["layer"] for layer in layers if layer["blocked"]]})
    return {"attack_id": attack_id, "input": text, "blocked": first is not None, "layers": layers}


@router.get("/scoreboard")
def scoreboard():
    """Attacks run so far, counted by the first layer that blocked each."""
    runs = [event for event in audit.events_for() if event["actor"] == "attack"]
    by_layer = {layer: 0 for layer in attacks.LAYERS}
    for event in runs:
        first = event["payload"].get("first_blocking_layer")
        if first in by_layer:
            by_layer[first] += 1
    return {"attacks": len(runs), "blocked": sum(by_layer.values()), "by_layer": by_layer}
