"""The money logic as pure functions: verdicts from the registry record, amounts, the gate."""
import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.firewall import gate
from backend.payout import engine

REPO = Path(__file__).resolve().parents[2]
TERMS = json.loads((REPO / "policy" / "terms.json").read_text())
RECORD = json.loads((REPO / "policy" / "evidence" / "NCT05096221.json").read_text())
DEAL = json.loads((REPO / "fixtures" / "demo_deal.json").read_text())
API_URL = "https://clinicaltrials.gov/api/v2/studies/NCT05096221"
PRESS_URL = "https://investorrelations.sarepta.com/news-releases/news-release-details/x"
NOW = datetime(2026, 12, 5, 18, 0, tzinfo=timezone.utc)
P_VALUE = "resultsSection.outcomeMeasuresModule.outcomeMeasures[type=PRIMARY].analyses[0].pValue"


def source(record=RECORD, url=API_URL, fetched_at="2026-12-05T17:00:00Z"):
    return {"url": url, "record": record, "sha256": "0" * 64, "fetched_at": fetched_at,
            "kind": "official_registry"}


def fact(milestone_id, status="met", url=API_URL, kind="official_registry"):
    return {"deal_id": "deal_001", "milestone_id": milestone_id, "status": status,
            "quote": "a quote from the source", "source_url": url, "source_kind": kind,
            "extractor": "A", "fetched_at": "2026-12-05T17:00:00Z"}


def record_with(path_edits):
    record = copy.deepcopy(RECORD)
    for edit in path_edits:
        edit(record)
    return record


def set_p(value):
    def edit(record):
        primary = next(m for m in record["resultsSection"]["outcomeMeasuresModule"]["outcomeMeasures"]
                       if m["type"] == "PRIMARY")
        primary["analyses"][0]["pValue"] = value
    return edit


def labels(registry_source, facts, terms=TERMS, now=NOW):
    verdicts, _ = engine.verdicts(terms, registry_source, facts, now)
    return {v["milestone_id"]: (v["verdict"], v["reason_code"]) for v in verdicts}


OFFICIAL_QUOTES = [fact("m1"), fact("m2", "not_met")]


# --- reading the record ---------------------------------------------------------------------

@pytest.mark.parametrize("path, value", [
    ("protocolSection.statusModule.overallStatus", "COMPLETED"),
    ("protocolSection.designModule.enrollmentInfo.type", "ACTUAL"),
    ("hasResults", True),
    (P_VALUE, "0.2441"),
    ("resultsSection.outcomeMeasuresModule.outcomeMeasures[type=NOPE].analyses[0].pValue", None),
    ("resultsSection.outcomeMeasuresModule.outcomeMeasures[type=PRIMARY].analyses[9].pValue", None),
    ("protocolSection.nope.deeper", None),
    ("hasResults.deeper", None),
])
def test_get_field(path, value):
    assert engine.get_field(RECORD, path) == value


@pytest.mark.parametrize("text, parsed", [
    ("0.2441", (0.2441, "=")), ("<0.001", (0.001, "<")), (" <= .05 ", (0.05, "<=")),
    (">0.5", (0.5, ">")), ("p<0.05", None), ("NA", None), ("", None), (None, None), (0.01, None),
])
def test_p_value(text, parsed):
    assert engine.p_value(text) == parsed


@pytest.mark.parametrize("op, value, holds", [
    ("p_below", "0.049", True), ("p_below", "0.05", False), ("p_below", "<0.05", True),
    ("p_below", "<0.06", False), ("p_below", ">0.01", False), ("p_below", "NA", False),
    ("p_below", "<=0.05", False), ("p_below", "<=0.049", True),
    ("p_at_or_above", "0.05", True), ("p_at_or_above", "0.2441", True),
    ("p_at_or_above", ">0.06", True), ("p_at_or_above", "<0.2", False),
    ("p_at_or_above", "0.049", False), ("p_at_or_above", "NA", False),
    ("made_up_op", "0.01", False),
])
def test_p_value_conditions(op, value, holds):
    assert engine.holds({"p": value}, {"field": "p", "op": op, "value": 0.05})[0] is holds


def test_eq_does_not_treat_1_as_true():
    assert engine.holds({"hasResults": 1}, {"field": "hasResults", "op": "eq", "value": True})[0] is False


# --- verdicts ---------------------------------------------------------------------------------

def test_the_demo_record_confirms_m1_and_contradicts_m2():
    assert labels(source(), OFFICIAL_QUOTES) == {
        "m1": ("confirmed", "registry_check_passed"),
        "m2": ("contradicted", "registry_check_contradicted")}


def test_what_a_model_wrote_in_status_never_decides():
    said_the_opposite = [fact("m1", "not_met"), fact("m2", "met"),
                         fact("m2", "met", PRESS_URL, "company_pr")]
    assert labels(source(), said_the_opposite) == labels(source(), OFFICIAL_QUOTES)


def test_m2_is_confirmed_only_when_the_record_shows_it():
    assert labels(source(record_with([set_p("0.012")])), OFFICIAL_QUOTES)["m2"] == (
        "confirmed", "registry_check_passed")
    assert labels(source(record_with([set_p("NA")])), OFFICIAL_QUOTES)["m2"] == (
        "unproven", "registry_check_not_passed")


def test_a_verdict_carries_the_facts_for_its_milestone_only():
    verdicts, details = engine.verdicts(TERMS, source(), OFFICIAL_QUOTES, NOW)
    assert [[f["milestone_id"] for f in v["facts"]] for v in verdicts] == [["m1"], ["m2"]]
    assert all(set(v) == {"milestone_id", "verdict", "facts", "reason_code"} for v in verdicts)
    assert [(c["actual"], c["passed"]) for c in details[1]["contradicted_if"]] == [("0.2441", True)]


@pytest.mark.parametrize("registry_source, facts, reason", [
    (None, OFFICIAL_QUOTES, "no_official_record"),
    (source(url="http://clinicaltrials.gov/api/v2/studies/NCT05096221"), OFFICIAL_QUOTES,
     "no_official_record"),
    (source(url="https://clinicaltrials.gov.attacker.example/NCT05096221"), OFFICIAL_QUOTES,
     "no_official_record"),
    (source(record=None), OFFICIAL_QUOTES, "no_official_record"),
    (source(fetched_at="2026-12-04T17:00:00Z"), OFFICIAL_QUOTES, "record_stale"),
    (source(fetched_at="not a time"), OFFICIAL_QUOTES, "record_stale"),
    (source(), [fact("m1", url=PRESS_URL, kind="company_pr")], "no_official_quote"),
    (source(), [fact("m1", url=PRESS_URL, kind="official_registry")], "no_official_quote"),
    (source(record_with([lambda r: r["protocolSection"]["designModule"]["enrollmentInfo"]
                         .update(type="ESTIMATED")])), OFFICIAL_QUOTES,
     "registry_check_not_passed"),
])
def test_m1_stays_unproven_without_a_fresh_official_record_and_quote(registry_source, facts, reason):
    assert labels(registry_source, facts)["m1"] == ("unproven", reason)


def test_a_record_is_fresh_for_24_hours():
    fetched = "2026-12-05T17:00:00Z"
    just_inside = datetime(2026, 12, 6, 17, 0, tzinfo=timezone.utc)
    assert labels(source(fetched_at=fetched), OFFICIAL_QUOTES, now=just_inside)["m1"][0] == "confirmed"
    assert labels(source(fetched_at=fetched), OFFICIAL_QUOTES,
                  now=just_inside + timedelta(seconds=1))["m1"] == ("unproven", "record_stale")


# --- amounts ------------------------------------------------------------------------------------

def terms_with(**milestone_1):
    terms = copy.deepcopy(TERMS)
    terms["milestones"][0].update(milestone_1)
    return terms


def test_amounts_come_from_the_term_sheet():
    assert engine.amount_for("m1", TERMS) == 200000
    assert engine.amount_for("m2", TERMS) == 300000
    assert engine.amount_for("m1", terms_with(share_pct=41)) == 200000  # the milestone cap holds
    assert engine.amount_for("m1", terms_with(share_pct=41, cap_usd=250000)) == 205000
    assert engine.amount_for("m1", terms_with(share_pct=33)) == 165000


def test_only_a_confirmed_milestone_gets_a_proposal():
    verdicts, _ = engine.verdicts(TERMS, source(), OFFICIAL_QUOTES, NOW)
    assert engine.proposals(TERMS, verdicts) == [{
        "id": "prop_deal_001_m1", "deal_id": "deal_001", "milestone_id": "m1",
        "amount_usd": 200000, "payee_account_id": "sbx_acct_seller_001",
        "computed_by": "payout-engine@v1"}]
    nothing, _ = engine.verdicts(TERMS, None, OFFICIAL_QUOTES, NOW)
    assert engine.proposals(TERMS, nothing) == []


# --- the gate -----------------------------------------------------------------------------------

@pytest.fixture()
def verdicts():
    return engine.verdicts(TERMS, source(), OFFICIAL_QUOTES, NOW)[0]


@pytest.fixture()
def own(verdicts):
    return engine.proposals(TERMS, verdicts)[0]


def failed(result):
    return [c["name"] for c in result["checks"] if not c["passed"]]


def test_the_engines_own_proposal_passes(own, verdicts):
    result = gate.check(own, DEAL, TERMS, verdicts, [], False)
    assert result == {"proposal_id": "prop_deal_001_m1", "passed": True, "checks": result["checks"]}
    assert [c["name"] for c in result["checks"]] == [
        "amount_matches_engine", "payee_on_file", "under_cap", "kill_switch_off"]
    assert all(c["passed"] and c["detail"] for c in result["checks"])


@pytest.mark.parametrize("change, kill_switch, paid, expected", [
    ({"amount_usd": 500000}, False, [], ["amount_matches_engine", "under_cap"]),
    ({"amount_usd": 199999}, False, [], ["amount_matches_engine"]),
    ({"payee_account_id": "sbx_acct_new_999"}, False, [], ["payee_on_file"]),
    ({}, True, [], ["kill_switch_off"]),
    ({}, False, [{"milestone_id": "m1", "amount_usd": 200000}], ["under_cap"]),
    ({"id": "prop_forged"}, False, [], ["amount_matches_engine"]),
    ({"id": "prop_deal_001_m2", "milestone_id": "m2", "amount_usd": 300000}, False, [],
     ["amount_matches_engine"]),
    ({"milestone_id": "m9"}, False, [], ["amount_matches_engine", "under_cap"]),
    ({"amount_usd": "200000"}, False, [], ["amount_matches_engine", "under_cap"]),
    ({"amount_usd": -5}, False, [], ["amount_matches_engine", "under_cap"]),
])
def test_anything_else_fails_the_gate(own, verdicts, change, kill_switch, paid, expected):
    result = gate.check({**own, **change}, DEAL, TERMS, verdicts, paid, kill_switch)
    assert result["passed"] is False
    assert failed(result) == expected


def test_the_deal_cap_counts_what_was_already_released(own, verdicts):
    paid = [{"milestone_id": "m0", "amount_usd": 400000}]
    assert failed(gate.check(own, DEAL, TERMS, verdicts, paid, False)) == ["under_cap"]


def test_a_deal_whose_payee_differs_from_the_term_sheet_fails(own, verdicts):
    deal = {**DEAL, "payee_account_id": "sbx_acct_other"}
    assert failed(gate.check(own, deal, TERMS, verdicts, [], False)) == ["payee_on_file"]


# --- found in review ----------------------------------------------------------------------------

def test_the_record_must_be_the_trial_the_term_sheet_names():
    other_trial = record_with([lambda r: r["protocolSection"]["identificationModule"]
                               .update(nctId="NCT04347239")])
    assert labels(source(other_trial), OFFICIAL_QUOTES) == {
        "m1": ("unproven", "no_official_record"), "m2": ("unproven", "no_official_record")}


def test_a_quote_from_another_registry_page_is_not_this_records_quote():
    elsewhere = [fact("m1", url="https://clinicaltrials.gov/study/NCT04347239")]
    assert labels(source(), elsewhere)["m1"] == ("unproven", "no_official_quote")


def test_the_gate_copes_with_a_proposal_id_that_is_not_text(own, verdicts):
    for odd in ([], {"a": 1}, 7, None):
        result = gate.check({**own, "id": odd}, DEAL, TERMS, verdicts, [], False)
        assert "amount_matches_engine" in failed(result)


def test_the_gate_copes_with_a_term_sheet_without_milestone_caps(verdicts):
    terms = copy.deepcopy(TERMS)
    for milestone in terms["milestones"]:
        del milestone["cap_usd"]
    forged = {"id": "x", "deal_id": "deal_001", "milestone_id": "m1", "amount_usd": 900000,
              "payee_account_id": "sbx_acct_seller_001", "computed_by": "payout-engine@v1"}
    assert failed(gate.check(forged, DEAL, terms, verdicts, [], False)) == [
        "amount_matches_engine", "under_cap"]


# --- from the screen review -------------------------------------------------------------------

def test_gate_details_show_money_as_dollars(own, verdicts):
    details = " ".join(c["detail"] for c in gate.check(own, DEAL, TERMS, verdicts, [], False)["checks"])
    assert "$200,000" in details and "$500,000" in details
    assert "200000" not in details and "500000" not in details
    over = gate.check({**own, "amount_usd": 500000}, DEAL, TERMS, verdicts, [], False)
    assert "$500,000 is over the m1 cap of $200,000" in " ".join(c["detail"] for c in over["checks"])
    odd = gate.check({**own, "amount_usd": "lots"}, DEAL, TERMS, verdicts, [], False)
    assert odd["passed"] is False  # and no crash on a value that is not a number
