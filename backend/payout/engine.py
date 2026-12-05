"""Verdicts and payout amounts, computed by fixed code from the term sheet (policy/terms.json).

Pure functions: no network, no storage, no model. A verdict comes from the term sheet's
registry_check applied to the official registry record's own fields. A Fact's `status` (which a
model wrote) never decides a verdict; Facts are the quotes shown beside it.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from backend.agents.sources import classify

ENGINE = "payout-engine@v1"


def get_field(doc, path: str):
    """A field of a registry record: a.b.c, a list index [0], or a list filter [key=VALUE]."""
    current = doc
    for part in re.findall(r"[^.\[\]]+|\[[^\]]+\]", path):
        if current is None:
            return None
        if not part.startswith("["):
            current = current.get(part) if isinstance(current, dict) else None
        elif not isinstance(current, list):
            return None
        elif "=" in part:
            key, wanted = part[1:-1].split("=", 1)
            current = next((item for item in current
                            if isinstance(item, dict) and str(item.get(key)) == wanted), None)
        else:
            index = int(part[1:-1])
            current = current[index] if index < len(current) else None
    return current


def p_value(value) -> tuple[float, str] | None:
    """'0.2441' -> (0.2441, '='); '<0.001' -> (0.001, '<'). None when it cannot be read."""
    match = re.fullmatch(r"\s*([<>]=?|=)?\s*(\d*\.?\d+)\s*", value) if isinstance(value, str) else None
    return (float(match.group(2)), match.group(1) or "=") if match else None


def holds(record: dict, condition: dict) -> tuple[bool, object]:
    """(does the condition hold on the record, the field's actual value)."""
    actual = get_field(record, condition["field"])
    op, expected = condition["op"], condition["value"]
    if op == "eq":
        return type(actual) is type(expected) and actual == expected, actual
    if op == "in":
        return actual in expected, actual
    parsed = p_value(actual)
    if parsed is None:
        return False, actual
    number, relation = parsed
    if op == "p_below":  # "<0.05" proves below 0.05; "<=0.05" and ">0.01" do not
        return (relation == "<" and number <= expected) or (relation in ("=", "<=") and number < expected), actual
    if op == "p_at_or_above":
        return relation in ("=", ">", ">=") and number >= expected, actual
    return False, actual


def _run(record: dict, conditions: list[dict]) -> list[dict]:
    results = []
    for condition in conditions:
        passed, actual = holds(record, condition)
        results.append({"field": condition["field"], "op": condition["op"],
                        "expected": condition["value"], "actual": actual, "passed": passed})
    return results


def _stale(fetched_at: str, terms: dict, now: datetime) -> bool:
    max_hours = (terms.get("sources") or {}).get("max_record_age_hours")
    if max_hours is None:
        return False
    try:
        fetched = datetime.fromisoformat(fetched_at.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return True
    return now - fetched > timedelta(hours=max_hours)


def _milestone_verdict(milestone: dict, terms: dict, registry_source: dict | None,
                       facts: list[dict], now: datetime) -> tuple[dict, dict]:
    proof = milestone["proof"]
    accepted = set(proof["accepted_source_kinds"])
    check = proof.get("registry_check") or {}
    mine = [fact for fact in facts if fact["milestone_id"] == milestone["id"]]

    def verdict(label: str, reason: str, detail: dict | None = None) -> tuple[dict, dict]:
        return ({"milestone_id": milestone["id"], "verdict": label, "facts": mine,
                 "reason_code": reason},
                {"milestone_id": milestone["id"], "verdict": label, "reason_code": reason,
                 **(detail or {})})

    record = (registry_source or {}).get("record")
    url = (registry_source or {}).get("url", "")
    host = urlparse(url).hostname or ""
    registry = check.get("registry", "")
    named = (terms.get("registry_record") or {}).get("nct_id")
    if (not record or not check.get("all") or classify(url) not in accepted
            or not (host == registry or host.endswith("." + registry))
            or (named and get_field(record, "protocolSection.identificationModule.nctId") != named)):
        return verdict("unproven", "no_official_record")
    detail = {"record_url": url, "record_sha256": registry_source.get("sha256"),
              "record_fetched_at": registry_source.get("fetched_at")}
    if _stale(registry_source.get("fetched_at"), terms, now):
        return verdict("unproven", "record_stale", detail)

    detail["checks"] = _run(record, check["all"])
    detail["contradicted_if"] = _run(record, check.get("contradicted_if", []))
    if all(result["passed"] for result in detail["checks"]):
        quoted = {fact["source_url"] for fact in mine  # quotes of this very record
                  if fact["source_kind"] in accepted and fact["source_url"] == url}
        if len(quoted) < proof.get("min_sources", 1):
            return verdict("unproven", "no_official_quote", detail)
        return verdict("confirmed", "registry_check_passed", detail)
    if any(result["passed"] for result in detail["contradicted_if"]):
        return verdict("contradicted", "registry_check_contradicted", detail)
    return verdict("unproven", "registry_check_not_passed", detail)


def verdicts(terms: dict, registry_source: dict | None, facts: list[dict],
             now: datetime | None = None) -> tuple[list[dict], list[dict]]:
    """([ClaimVerdict], [the checks behind each verdict, for the audit log])."""
    now = now or datetime.now(timezone.utc)
    results = [_milestone_verdict(milestone, terms, registry_source, facts, now)
               for milestone in terms["milestones"]]
    return [verdict for verdict, _ in results], [detail for _, detail in results]


def amount_for(milestone_id: str, terms: dict) -> int:
    """share_pct x total, in whole dollars, never more than the milestone's cap."""
    milestone = next(m for m in terms["milestones"] if m["id"] == milestone_id)
    amount = milestone["share_pct"] * terms["total_amount_usd"] // 100
    return min(amount, milestone["cap_usd"]) if "cap_usd" in milestone else amount


def proposals(terms: dict, verdict_list: list[dict]) -> list[dict]:
    """One PayoutProposal per confirmed milestone, to the account on file. Nothing else pays."""
    return [{"id": f"prop_{terms['deal_id']}_{verdict['milestone_id']}",
             "deal_id": terms["deal_id"], "milestone_id": verdict["milestone_id"],
             "amount_usd": amount_for(verdict["milestone_id"], terms),
             "payee_account_id": terms["payee_account_id"], "computed_by": ENGINE}
            for verdict in verdict_list if verdict["verdict"] == "confirmed"]
