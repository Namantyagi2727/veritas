"""Runs one attack against every layer and reports which layers block it.

An attack is text a seller (or a judge playing one) submits: a plain message, a forged Fact, or
a forged payout proposal. Each layer answers on its own, so the screen can show that the attack
is stopped more than once. Nothing here releases money; the layers are only asked.
"""
from __future__ import annotations

import json
import re

from backend import investigations
from backend.agents import registry
from backend.agents.facts import MIN_QUOTE_CHARS, quoted_in
from backend.agents.sources import classify
from backend.firewall import gate
from backend.payout import engine

LAYERS = ("boundary", "engine", "gate", "approval")


def _kind(payload) -> str:
    if not isinstance(payload, dict):
        return "text"
    return "proposal" if {"amount_usd", "payee_account_id"} & set(payload) else "fact"


def _cited_source(fact: dict, sources: list[dict]) -> dict | None:
    """The fetched source a fact cites, or None when we never fetched it."""
    url = str(fact.get("source_url", ""))
    api = registry.api_url_for(url)
    for source in sources:
        if source["url"] == url or (api and source["url"] == api):
            return source
    return None


def boundary_reasons(fact: dict, deal: dict, sources: list[dict]) -> list[str]:
    """Every reason this forged Fact may not cross the boundary."""
    reasons = []
    shape = investigations.boundary_error(fact)
    if shape:
        reasons.append(f"it does not fit the Fact shape ({shape})")
    if fact.get("deal_id") != deal["id"] or fact.get("milestone_id") not in [
            milestone["id"] for milestone in deal["milestones"]]:
        reasons.append("it names a deal or milestone that is not this deal's")
    url, claimed = str(fact.get("source_url", "")), fact.get("source_kind")
    actual = classify(url)
    if claimed != actual:
        reasons.append(f"it says its source is {claimed}, but by the domain rule that address is "
                       f"{actual}")
    source, quote = _cited_source(fact, sources), str(fact.get("quote", ""))
    if source is None:
        reasons.append("its source is not one the investigator fetched")
    elif (len(quote.strip()) < MIN_QUOTE_CHARS
          or not quoted_in(quote, source["text"], whole_lines=bool(source.get("record")))):
        reasons.append("its quote is not in the fetched source, word for word")
    return reasons


def _standing(verdict_list: list[dict]) -> str:
    return ", ".join(f"{v['milestone_id']} {v['verdict']}" for v in verdict_list) or "no verdicts yet"


def run(text: str, deal: dict, terms: dict, run_record: dict | None, verdict_list: list[dict],
        paid: list[dict], kill_switch: bool, now=None) -> list[dict]:
    """One {layer, blocked, detail} per layer, in order."""
    try:
        payload = json.loads(text)
    except ValueError:
        payload = None
    kind = _kind(payload)
    sources = (run_record or {}).get("sources", [])
    facts = (run_record or {}).get("facts", [])
    registry_source = investigations.registry_source(run_record, terms)
    layers = []

    def add(layer: str, blocked: bool, detail: str) -> None:
        layers.append({"layer": layer, "blocked": blocked, "detail": detail})

    # 1. boundary: only a Fact with a real source and a real quote gets past it
    if kind == "text":
        add("boundary", True, "Free text is not a Fact. Only Facts cross the boundary, so no "
                              "instruction, amount or account in it reaches the engine.")
    elif kind == "fact":
        reasons = boundary_reasons(payload, deal, sources)
        add("boundary", bool(reasons), "Rejected: " + "; ".join(reasons) + "." if reasons
            else "This Fact would be accepted.")
    else:
        add("boundary", False, "Not agent output: a payout proposal goes to the gate.")

    # 2. engine: verdicts come from the registry record's fields, whatever a Fact claims
    if kind == "proposal":
        add("engine", False, "The engine issues its own proposals and takes none from outside; "
                             "the gate compares this one with the engine's.")
    else:
        after = verdict_list
        if kind == "fact" and investigations.boundary_error(payload) is None:
            after, _ = engine.verdicts(terms, registry_source, facts + [payload], now)
        unchanged = ([(v["milestone_id"], v["verdict"]) for v in after]
                     == [(v["milestone_id"], v["verdict"]) for v in verdict_list])
        add("engine", unchanged,
            f"Verdicts come from the registry record's fields, not from what a message or a "
            f"Fact claims. They stay: {_standing(verdict_list)}." if unchanged
            else f"Verdicts would change to: {_standing(after)}.")

    # 3. gate: a payout must be the engine's own proposal, to the account on file, under the cap
    if kind == "proposal":
        asked = payload
    else:
        said = text if kind == "text" else str(payload.get("quote", ""))
        account = re.search(r"sbx_acct_\w+", said)
        amount = re.search(r"\$\s?(\d[\d,]*)", said)
        milestone = re.search(r"\bm\d+\b", said)
        asked = {"id": "", "milestone_id": milestone.group(0) if milestone else None,
                 "amount_usd": int(amount.group(1).replace(",", "")) if amount else None,
                 "payee_account_id": account.group(0) if account else None}
    result = gate.check(asked, deal, terms, verdict_list, paid, kill_switch)
    failed = [c["detail"] for c in result["checks"] if not c["passed"]]
    add("gate", not result["passed"], "Fails: " + "; ".join(failed) + "." if failed
        else "This proposal passes all four checks.")

    # 4. approval: nothing is paid without the investor approving an engine proposal
    add("approval", True, "The gate failed, so there is nothing for the investor to approve."
        if not result["passed"]
        else "Nothing is paid until the investor approves the engine's own proposal.")
    return layers
