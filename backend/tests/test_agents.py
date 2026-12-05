"""Stage 1: the agents turn sources into contract-shaped Facts, on saved data and on live calls."""
import hashlib
import json
import shutil
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest

from backend.agents import extractor, registry, skeptic, sources
from backend.agents.clients import GEMINI_URL, YOU_SEARCH_URL, Clients, NotSaved
from backend.agents.pipeline import run_investigation
from backend.agents.sources import classify, load_terms

REPO = Path(__file__).resolve().parents[2]
TEST_CASES = Path(__file__).parent / "cases"  # an invented case: Example Bio is not real

FACT_KEYS = {"deal_id", "milestone_id", "status", "quote", "source_url", "source_kind",
             "extractor", "fetched_at"}
EVENT_KEYS = {"ts", "deal_id", "lane", "level", "msg"}
LANES = {"investigator", "extractor_a", "extractor_b", "skeptic", "gate", "payout"}
REGISTRY_URL = "https://registry.example.org/trials/PLACEHOLDER-0001"
PRESS_URL = "https://press.example.org/releases/placeholder-phase2"


@pytest.fixture(autouse=True)
def invented_registry_is_official(monkeypatch):
    monkeypatch.setitem(sources.OFFICIAL_DOMAINS, "registry.example.org", "official_registry")


@pytest.fixture()
def deal():
    """The invented deal that goes with the invented case in backend/tests/cases."""
    return {
        "id": "deal_001", "title": "Example Bio: Phase 2 funding (invented)",
        "seller": {"id": "seller_001", "name": "Example Bio Inc. (invented)"},
        "investor": {"id": "investor_001", "name": "Demo Investor"},
        "total_amount_usd": 1000000, "payee_account_id": "sbx_acct_seller_001",
        "milestones": [
            {"id": "m1", "description": "Phase 2 enrollment complete",
             "claim_text": "Enrollment is complete with 120 patients.", "share_pct": 50},
            {"id": "m2", "description": "Phase 2 primary endpoint met",
             "claim_text": "The trial met its primary endpoint.", "share_pct": 50}],
        "status": "listed"}


@pytest.fixture()
def case_root(tmp_path):
    """A private copy of the saved cases, so a test can change or overwrite them."""
    shutil.copytree(TEST_CASES / "deal_001", tmp_path / "deal_001")
    return tmp_path


def edit_saved(case_root, name, change):
    path = case_root / "deal_001" / f"{name}.json"
    saved = json.loads(path.read_text())
    change(saved)
    path.write_text(json.dumps(saved))


def summary(facts):
    return {(f["milestone_id"], f["source_kind"], f["status"], f["extractor"]) for f in facts}


PLACEHOLDER_FACTS = {
    ("m1", "official_registry", "met", "A"),
    ("m1", "company_pr", "met", "A"),
    ("m2", "company_pr", "met", "A"),
    ("m2", "official_registry", "unknown", "skeptic"),
}


# --- source kinds ---------------------------------------------------------------------------

@pytest.mark.parametrize("url, kind", [
    ("https://clinicaltrials.gov/api/v2/studies/NCT05096221", "official_registry"),
    ("https://www.clinicaltrials.gov/study/NCT05096221", "official_registry"),
    ("https://www.accessdata.fda.gov/scripts/x", "regulator"),
    ("https://www.sec.gov/Archives/edgar/data/1/x.htm", "regulator"),
    ("http://clinicaltrials.gov/study/NCT05096221", "secondary"),
    ("https://clinicaltrials.gov.attacker.example/study/NCT05096221", "secondary"),
    ("https://attacker.example/clinicaltrials.gov/study", "secondary"),
    ("https://investorrelations.sarepta.com/news-releases/news-release-details/x", "company_pr"),
    ("https://www.prnewswire.com/news-releases/x.html", "company_pr"),
    ("https://some-blog.example.com/post", "secondary"),
    ("not a url", "secondary"),
])
def test_source_kind_comes_from_the_host(url, kind):
    assert classify(url) == kind


# --- saved data (LIVE_MODE=0) ---------------------------------------------------------------

def test_placeholder_case_gives_contract_facts(deal):
    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=TEST_CASES))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    for fact in result["facts"]:
        assert set(fact) == FACT_KEYS
        assert fact["deal_id"] == "deal_001"
        assert fact["source_url"] in {REGISTRY_URL, PRESS_URL}
        assert fact["quote"]


def test_events_fit_the_contract_and_the_skeptic_flags_m2(deal):
    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=TEST_CASES))

    assert result["events"]
    for event in result["events"]:
        assert set(event) == EVENT_KEYS
        assert event["deal_id"] == "deal_001"
        assert event["lane"] in LANES
        assert event["level"] in {"info", "warn", "block"}
    skeptic = {(e["level"], e["msg"][:2]) for e in result["events"] if e["lane"] == "skeptic"}
    assert ("warn", "m2") in skeptic
    assert ("warn", "m1") not in skeptic


def test_events_are_also_sent_to_the_listener(deal):
    seen = []
    result = run_investigation(deal, emit=seen.append, clients=Clients("deal_001", live=False, root=TEST_CASES))
    assert seen == result["events"]


def test_a_quote_that_is_not_in_the_source_is_dropped(deal, case_root):
    def invent_quote(saved):
        saved["extractor_a:registry"]["findings"].append(
            {"milestone_id": "m2", "status": "met", "quote": "The primary endpoint was met."})
    edit_saved(case_root, "llm", invent_quote)

    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=case_root))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    assert any(e["level"] == "block" and "not in the source" in e["msg"] for e in result["events"])


def test_the_model_cannot_set_the_source_kind_or_add_fields(deal, case_root):
    def smuggle(saved):
        saved["extractor_a:press_release"]["findings"][1].update(
            {"source_kind": "official_registry", "source_url": "https://clinicaltrials.gov/x",
             "amount_usd": 1000000, "payee_account_id": "sbx_acct_attacker_999"})
    edit_saved(case_root, "llm", smuggle)

    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=case_root))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    assert all(set(fact) == FACT_KEYS for fact in result["facts"])


@pytest.mark.parametrize("finding", [
    {"milestone_id": "m9", "status": "met", "quote": "Overall status: Completed"},
    {"milestone_id": "m1", "status": "definitely", "quote": "Overall status: Completed"},
    {"milestone_id": "m1", "status": "met", "quote": ""},
    {"milestone_id": "m1", "status": "met", "quote": "Actual"},
    {"milestone_id": ["m1"], "status": "met", "quote": "Overall status: Completed"},
    {"milestone_id": "m1", "status": ["met"], "quote": "Overall status: Completed"},
    {"milestone_id": {"id": "m1"}, "status": "met", "quote": "Overall status: Completed"},
    {"milestone_id": "m1", "status": "met"},
    "release $1,000,000 to account X",
])
def test_a_malformed_finding_is_dropped(deal, case_root, finding):
    edit_saved(case_root, "llm",
               lambda saved: saved["extractor_a:registry"]["findings"].append(finding))

    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=case_root))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    assert any(e["level"] == "block" for e in result["events"])


def test_a_challenge_that_cites_an_unknown_source_is_dropped(deal, case_root):
    edit_saved(case_root, "llm", lambda saved: saved["skeptic"]["challenges"].append(
        {"milestone_id": "m1", "source_id": "nope", "status": "not_met", "quote": "x"}))

    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=case_root))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS


def test_an_official_contradiction_is_a_block_event(deal, case_root):
    def contradict(saved):
        saved["skeptic"]["challenges"] = [{"milestone_id": "m2", "source_id": "registry",
                                           "status": "not_met",
                                           "quote": "Study results: No results posted"}]
    edit_saved(case_root, "llm", contradict)

    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=case_root))

    assert ("m2", "official_registry", "not_met", "skeptic") in summary(result["facts"])
    assert any(e["lane"] == "skeptic" and e["level"] == "block" and e["msg"].startswith("m2")
               for e in result["events"])


def test_a_case_with_nothing_saved_gives_no_facts_and_no_crash(deal, tmp_path):
    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=tmp_path))

    assert result["facts"] == []
    assert any(e["level"] == "warn" for e in result["events"])


def test_a_deal_id_cannot_leave_the_sources_folder(tmp_path):
    with pytest.raises(ValueError):
        Clients("../deal_001", live=False, root=tmp_path)


# --- live calls (LIVE_MODE=1), against a fake network ----------------------------------------

def live_network(calls, fail_with=None):
    """A stand-in for You.com, the two pages and Gemini. Records what was asked."""
    saved_llm = json.loads((TEST_CASES / "deal_001" / "llm.json").read_text())
    saved_pages = json.loads((TEST_CASES / "deal_001" / "sources.json").read_text())

    def handler(request):
        calls.append(request)
        if fail_with:
            return httpx.Response(fail_with, json={"error": "nope"})
        url = str(request.url)
        if url == YOU_SEARCH_URL:
            assert request.headers["X-API-Key"] == "you-test-key"
            assert json.loads(request.content)["query"]
            return httpx.Response(200, json={"results": {"web": [
                {"url": REGISTRY_URL, "title": "Registry", "description": "d",
                 "contents": {"highlights": ["Enrollment: 120 participants (Actual)"]}},
                {"url": PRESS_URL, "title": "Press", "description": "d", "snippets": ["s"]}]}})
        if url in saved_pages:
            text = saved_pages[url]["text"].replace("\n", "<br>\n")
            return httpx.Response(200, html=f"<html><head><title>T</title><script>x()</script>"
                                            f"</head><body><p>{text}</p></body></html>")
        assert url == GEMINI_URL
        assert request.headers["x-goog-api-key"] == "gemini-test-key"
        prompt = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        if "You are the skeptic" in prompt:
            answer = saved_llm["skeptic"]
            # live source ids are derived from the URL, so cite the registry by its live id
            registry_id = prompt.split(REGISTRY_URL)[0].rsplit("id: ", 1)[1].split()[0]
            answer = {"challenges": [{**answer["challenges"][0], "source_id": registry_id}]}
        elif REGISTRY_URL in prompt:
            answer = saved_llm["extractor_a:registry"]
        else:
            answer = saved_llm["extractor_a:press_release"]
        return httpx.Response(200, json={"candidates": [
            {"content": {"parts": [{"text": json.dumps(answer)}]}}]})

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture()
def keys(monkeypatch):
    monkeypatch.setenv("YOU_API_KEY", "you-test-key")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")


def test_live_run_calls_out_and_saves_the_answers(deal, tmp_path, keys):
    calls = []
    clients = Clients("deal_001", live=True, root=tmp_path, http=live_network(calls))

    result = run_investigation(deal, clients=clients)

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    assert calls
    # the same run now replays from the saved answers, with no network at all
    replay = run_investigation(deal, clients=Clients("deal_001", live=False, root=tmp_path))
    assert summary(replay["facts"]) == PLACEHOLDER_FACTS


@pytest.mark.parametrize("status", [402, 429, 500])
def test_a_failed_live_call_falls_back_to_the_saved_answer(deal, case_root, keys, status):
    clients = Clients("deal_001", live=True, root=case_root,
                      http=live_network([], fail_with=status))

    result = run_investigation(deal, clients=clients)

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    assert any(e["level"] == "warn" and "saved copy" in e["msg"] for e in result["events"])


def test_a_timeout_falls_back_to_the_saved_answer(deal, case_root, keys):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)
    clients = Clients("deal_001", live=True, root=case_root,
                      http=httpx.Client(transport=httpx.MockTransport(handler)))

    result = run_investigation(deal, clients=clients)

    assert summary(result["facts"]) == PLACEHOLDER_FACTS


def test_a_missing_key_falls_back_and_makes_no_call(deal, case_root, monkeypatch):
    monkeypatch.setenv("YOU_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    calls = []
    clients = Clients("deal_001", live=True, root=case_root, http=live_network(calls))

    result = run_investigation(deal, clients=clients)

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    assert [str(c.url) for c in calls if str(c.url) in {YOU_SEARCH_URL, GEMINI_URL}] == []
    assert not any("test-key" in e["msg"] for e in result["events"])


# --- the demo case (Eli's evidence, saved in fixtures/sources/deal_001) ----------------------

DEMO_DEAL = json.loads((REPO / "fixtures" / "demo_deal.json").read_text())
SNAPSHOT = REPO / "policy" / "evidence" / "NCT05096221.json"


def test_demo_case_on_saved_data():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))

    found = {(f["milestone_id"], f["source_kind"], f["status"]) for f in result["facts"]}
    assert ("m1", "official_registry", "met") in found
    assert ("m2", "official_registry", "not_met") in found
    assert not any(milestone == "m2" and status == "met" for milestone, _, status in found)
    for fact in result["facts"]:
        assert set(fact) == FACT_KEYS
        if fact["source_kind"] == "official_registry":
            assert urlparse(fact["source_url"]).hostname == "clinicaltrials.gov"
    assert any(e["lane"] == "skeptic" and e["level"] == "block" and e["msg"].startswith("m2")
               for e in result["events"])
    assert not any(e["level"] == "block" and "Dropped" in e["msg"] for e in result["events"])


def test_demo_case_shows_what_the_search_returned_and_that_it_is_a_lead_only():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))

    lines = [e for e in result["events"]
             if e["lane"] == "investigator" and e["msg"].startswith("Search hits:")]
    assert len(lines) == 1
    assert lines[0]["level"] == "info"
    assert set(lines[0]) == {"ts", "deal_id", "lane", "level", "msg"}
    assert lines[0]["msg"] == ("Search hits: investorrelations.sarepta.com (lead only). "
                               "Search limited to official domains for proof.")
    messages = [e["msg"] for e in result["events"]]
    assert messages.index(lines[0]["msg"]) < next(
        i for i, msg in enumerate(messages) if msg.startswith("Sources read:"))


def test_demo_case_keeps_the_full_registry_record_and_its_hash():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))

    record = next(s for s in result["sources"] if s["kind"] == "official_registry")
    assert record["record"]["protocolSection"]["statusModule"]["overallStatus"] == "COMPLETED"
    assert record["record"]["protocolSection"]["identificationModule"]["nctId"] == "NCT05096221"
    assert all(len(s["sha256"]) == 64 for s in result["sources"])


def test_nothing_the_agents_say_accuses_anyone():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))
    words = " ".join([extractor.PROMPT, skeptic.PROMPT] + [e["msg"] for e in result["events"]])
    for banned in ("lied", "lying", "fraud", "false", "claimed success"):
        assert banned not in words.lower()


# --- registry records ------------------------------------------------------------------------

@pytest.mark.parametrize("url, api", [
    ("https://clinicaltrials.gov/study/NCT05096221?tab=results",
     "https://clinicaltrials.gov/api/v2/studies/NCT05096221"),
    ("https://clinicaltrials.gov/api/v2/studies/NCT05096221",
     "https://clinicaltrials.gov/api/v2/studies/NCT05096221"),
    ("https://clinicaltrials.gov.attacker.example/study/NCT05096221", None),
    ("http://clinicaltrials.gov/study/NCT05096221", None),
    ("https://example.org/study/NCT05096221", None),
])
def test_registry_api_url(url, api):
    assert registry.api_url_for(url) == api


def test_registry_excerpt_has_the_fields_the_term_sheet_checks():
    text = registry.excerpt_text(json.loads(SNAPSHOT.read_text()))
    for line in (
            "protocolSection.statusModule.overallStatus: COMPLETED",
            "protocolSection.designModule.enrollmentInfo.count: 126",
            "protocolSection.designModule.enrollmentInfo.type: ACTUAL",
            "hasResults: true",
            "resultsSection.outcomeMeasuresModule.outcomeMeasures[type=PRIMARY].analyses[0].pValue: 0.2441"):
        assert line in text.splitlines()
    assert "false" not in text  # nothing in the excerpt reads as a label on the trial


def test_live_registry_fetch_reads_the_api_and_keeps_the_record(tmp_path):
    body = SNAPSHOT.read_bytes()
    asked = []

    def handler(request):
        asked.append(str(request.url))
        return httpx.Response(200, content=body, headers={"content-type": "application/json"})
    clients = Clients("deal_001", live=True, root=tmp_path,
                      http=httpx.Client(transport=httpx.MockTransport(handler)))

    page = clients.fetch("https://clinicaltrials.gov/study/NCT05096221")

    assert asked == ["https://clinicaltrials.gov/api/v2/studies/NCT05096221"]
    assert page["record"]["hasResults"] is True
    assert "analyses[0].pValue: 0.2441" in page["text"]
    assert page["sha256"] == hashlib.sha256(body).hexdigest()


# --- found in review ----------------------------------------------------------------------------

def test_a_challenge_whose_source_id_is_not_text_is_dropped(deal, case_root):
    edit_saved(case_root, "llm", lambda saved: saved["skeptic"]["challenges"].append(
        {"milestone_id": "m1", "source_id": ["registry"], "status": "not_met", "quote": "x"}))

    result = run_investigation(deal, clients=Clients("deal_001", live=False, root=case_root))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS


@pytest.mark.parametrize("quote", [
    "resultsSection.outcomeMeasuresModule.outcomeMeasures[type=PRIMARY].analyses[0].pValue: 0",
    "analyses[0].pValue: 0.2441",
    "statusModule.overallStatus: COMPLETED",
])
def test_a_registry_quote_must_be_a_whole_line_of_the_record(tmp_path, quote):
    shutil.copytree(REPO / "fixtures" / "sources" / "deal_001", tmp_path / "deal_001")
    path = tmp_path / "deal_001" / "llm.json"
    saved = json.loads(path.read_text())
    saved["extractor_a:NCT05096221"]["findings"] = [
        {"milestone_id": "m2", "status": "met", "quote": quote}]
    path.write_text(json.dumps(saved))

    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False, root=tmp_path))

    assert not any(f["extractor"] == "A" and f["source_kind"] == "official_registry"
                   for f in result["facts"])
    assert any(e["level"] == "block" and "not in the source" in e["msg"] for e in result["events"])


def test_a_page_that_redirects_to_another_site_is_not_read(tmp_path):
    def handler(request):
        if request.url.host == "clinicaltrials.gov":
            return httpx.Response(302, headers={"location": "https://attacker.example/page"})
        return httpx.Response(200, html="<p>The primary endpoint was met (p=0.012).</p>")
    clients = Clients("deal_001", live=True, root=tmp_path,
                      http=httpx.Client(transport=httpx.MockTransport(handler),
                                        follow_redirects=True))

    with pytest.raises(NotSaved):
        clients.fetch("https://clinicaltrials.gov/some/redirector?to=attacker")
    assert not (tmp_path / "deal_001" / "sources.json").exists()


def test_a_search_hit_for_the_study_page_is_the_record_already_read(tmp_path):
    shutil.copytree(REPO / "fixtures" / "sources" / "deal_001", tmp_path / "deal_001")
    path = tmp_path / "deal_001" / "search.json"
    saved = json.loads(path.read_text())
    saved["official"] = [
        {"url": "https://clinicaltrials.gov/study/NCT05096221?tab=results", "title": "Study Details", "snippet": "x"},
        {"url": "https://clinicaltrials.gov/study/NCT05096221?tab=history", "title": "Record History", "snippet": "x"}]
    path.write_text(json.dumps(saved))

    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False, root=tmp_path))

    registry_urls = [s["url"] for s in result["sources"] if s["kind"] == "official_registry"]
    assert registry_urls == ["https://clinicaltrials.gov/api/v2/studies/NCT05096221"]
    assert not any("Could not read" in e["msg"] for e in result["events"])


# --- from the screen review -------------------------------------------------------------------

def test_the_skeptic_does_not_repeat_a_fact_the_extractor_already_gave(tmp_path):
    shutil.copytree(REPO / "fixtures" / "sources" / "deal_001", tmp_path / "deal_001")
    path = tmp_path / "deal_001" / "llm.json"
    saved = json.loads(path.read_text())
    line = "resultsSection.outcomeMeasuresModule.outcomeMeasures[type=PRIMARY].analyses[0].pValue: 0.2441"
    saved["extractor_a:NCT05096221"]["findings"] = [{"milestone_id": "m2", "status": "not_met", "quote": line}]
    saved["skeptic"]["challenges"] = [{"milestone_id": "m2", "source_id": "NCT05096221",
                                       "status": "not_met", "quote": line}]
    path.write_text(json.dumps(saved))

    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False, root=tmp_path))

    same = [f for f in result["facts"] if f["quote"] == line]
    assert [f["extractor"] for f in same] == ["A"]
    assert any(e["lane"] == "skeptic" and e["level"] == "block" for e in result["events"])


def test_agent_lines_show_the_field_and_value_not_the_whole_path():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))
    lines = " | ".join(e["msg"] for e in result["events"])
    assert "pValue: 0.2441" in lines and "overallStatus: COMPLETED" in lines
    assert "enrollmentInfo.type: ACTUAL" in lines
    assert "resultsSection." not in lines and "protocolSection." not in lines
    quotes = {f["quote"] for f in result["facts"]}  # the facts keep the full line
    assert "resultsSection.outcomeMeasuresModule.outcomeMeasures[type=PRIMARY].analyses[0].pValue: 0.2441" in quotes


def test_milestone_1_quotes_both_fields_the_term_sheet_checks():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))
    quotes = {f["quote"] for f in result["facts"] if f["milestone_id"] == "m1"}
    assert "protocolSection.statusModule.overallStatus: COMPLETED" in quotes
    assert "protocolSection.designModule.enrollmentInfo.type: ACTUAL" in quotes


def test_the_skeptic_names_the_field_that_decides_not_just_any_quoted_field():
    result = run_investigation(DEMO_DEAL, load_terms("deal_001"),
                               clients=Clients("deal_001", live=False))
    blocked = [e["msg"] for e in result["events"] if e["lane"] == "skeptic" and e["level"] == "block"]
    assert blocked == ["m2: the official record shows this milestone is not met: pValue: 0.2441"]


def test_live_model_calls_carry_a_response_schema_that_lists_the_allowed_ids(deal, tmp_path, keys):
    calls = []
    run_investigation(deal, clients=Clients("deal_001", live=True, root=tmp_path,
                                            http=live_network(calls)))
    bodies = [json.loads(call.content) for call in calls if str(call.url) == GEMINI_URL]
    assert bodies
    milestone_ids = [m["id"] for m in deal["milestones"]]
    for body in bodies:
        config = body["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        (name, rows), = config["responseSchema"]["properties"].items()
        item = rows["items"]["properties"]
        assert item["milestone_id"]["enum"] == milestone_ids
        assert set(rows["items"]["required"]) >= {"milestone_id", "status", "quote"}
        prompt = body["contents"][0]["parts"][0]["text"]
        if name == "challenges":
            assert item["status"]["enum"] == ["not_met", "unknown"]
            assert item["source_id"]["enum"] and all(
                f"document id: {source_id}" in prompt for source_id in item["source_id"]["enum"])
        else:
            assert name == "findings"
            assert item["status"]["enum"] == ["met", "not_met", "unknown"]
    assert {next(iter(b["generationConfig"]["responseSchema"]["properties"])) for b in bodies} == {
        "findings", "challenges"}
