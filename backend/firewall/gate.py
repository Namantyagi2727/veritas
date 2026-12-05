"""The gate: four checks every payout proposal must pass before a person may approve it.

Pure function. It recomputes the engine's own proposals from the term sheet and compares, so a
proposal that was edited, invented or replayed fails here whatever it says about itself.
"""
from __future__ import annotations

from backend.payout import engine


def usd(amount) -> str:
    """$200,000 for a whole number; anything else (a forged value) is shown as it came."""
    return f"${amount:,}" if isinstance(amount, int) and not isinstance(amount, bool) else repr(amount)


def check(proposal: dict, deal: dict, terms: dict, verdict_list: list[dict],
          paid: list[dict], kill_switch: bool) -> dict:
    """GateResult for a proposal. `paid` is the deal's payouts already sent (ledger rows)."""
    milestone_id = proposal.get("milestone_id")
    amount = proposal.get("amount_usd")
    issued = {p["id"]: p for p in engine.proposals(terms, verdict_list)}
    proposal_id = proposal.get("id")
    own = issued.get(proposal_id) if isinstance(proposal_id, str) else None
    for_milestone = next((p for p in issued.values() if p["milestone_id"] == milestone_id), None)
    milestone = next((m for m in terms["milestones"] if m["id"] == milestone_id), None)
    checks = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    if own is not None:
        add("amount_matches_engine", amount == own["amount_usd"] and milestone_id == own["milestone_id"],
            f"{usd(amount)} against the engine's {usd(own['amount_usd'])} for {own['milestone_id']}")
    elif for_milestone is not None:
        add("amount_matches_engine", False,
            f"not a proposal the engine issued; the engine's own amount for {milestone_id} is "
            f"{usd(for_milestone['amount_usd'])}")
    else:
        add("amount_matches_engine", False,
            f"the engine releases nothing for {milestone_id}: the milestone is not confirmed")

    on_file = terms["payee_account_id"]
    add("payee_on_file", proposal.get("payee_account_id") == on_file == deal["payee_account_id"],
        f"{proposal.get('payee_account_id')} against the account on file, {on_file}")

    already = sum(row["amount_usd"] for row in paid)
    cap = (milestone or {}).get("cap_usd", terms["cap_usd"])
    if milestone is None or not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        add("under_cap", False, "no such milestone, or the amount is not a whole dollar amount")
    elif any(row["milestone_id"] == milestone_id for row in paid):
        add("under_cap", False, f"{milestone_id} was already paid once; a milestone pays one time")
    elif amount > cap:
        add("under_cap", False, f"{usd(amount)} is over the {milestone_id} cap of {usd(cap)}")
    elif already + amount > terms["cap_usd"]:
        add("under_cap", False,
            f"{usd(already)} already released plus {usd(amount)} is over the deal cap of "
            f"{usd(terms['cap_usd'])}")
    else:
        add("under_cap", True, f"{usd(amount)} is within the {milestone_id} cap and the deal cap "
                               f"of {usd(terms['cap_usd'])}")

    add("kill_switch_off", not kill_switch,
        "kill switch is on: nothing is released" if kill_switch else "kill switch is off")
    return {"proposal_id": proposal_id if isinstance(proposal_id, str) else "",
            "passed": all(result["passed"] for result in checks), "checks": checks}
