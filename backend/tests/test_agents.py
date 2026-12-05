"""Stage 1: the agents turn sources into contract-shaped Facts, on saved data and on live calls."""
import json
import shutil

import httpx
import pytest

from backend import stubs
from backend.agents.clients import GEMINI_URL, SOURCES_DIR, YOU_SEARCH_URL, Clients
from backend.agents.pipeline import run_investigation
from backend.agents.sources import classify

FACT_KEYS = {"deal_id", "milestone_id", "status", "quote", "source_url", "source_kind",
             "extractor", "fetched_at"}
EVENT_KEYS = {"ts", "deal_id", "lane", "level", "msg"}
LANES = {"investigator", "extractor_a", "extractor_b", "skeptic", "gate", "payout"}
REGISTRY_URL = "https://registry.example.org/trials/PLACEHOLDER-0001"
PRESS_URL = "https://press.example.org/releases/placeholder-phase2"


@pytest.fixture()
def deal():
    return stubs.find_deal("deal_001")


@pytest.fixture()
def case_root(tmp_path):
    """A private copy of the saved cases, so a test can change or overwrite them."""
    shutil.copytree(SOURCES_DIR / "deal_001", tmp_path / "deal_001")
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
    ("https://clinicaltrials.gov/study/NCT00000000", "official_registry"),
    ("https://www.clinicaltrials.gov/study/NCT00000000", "official_registry"),
    ("https://www.accessdata.fda.gov/scripts/x", "regulator"),
    ("https://www.prnewswire.com/news-releases/x.html", "company_pr"),
    ("https://some-blog.example.com/post", "secondary"),
    ("https://clinicaltrials.gov.attacker.example/study/NCT00000000", "secondary"),
    ("https://attacker.example/clinicaltrials.gov/study", "secondary"),
    ("not a url", "secondary"),
])
def test_source_kind_comes_from_the_host(url, kind):
    assert classify(url) == kind


# --- saved data (LIVE_MODE=0) ---------------------------------------------------------------

def test_placeholder_case_gives_contract_facts(deal):
    result = run_investigation(deal, clients=Clients("deal_001", live=False))

    assert summary(result["facts"]) == PLACEHOLDER_FACTS
    for fact in result["facts"]:
        assert set(fact) == FACT_KEYS
        assert fact["deal_id"] == "deal_001"
        assert fact["source_url"] in {REGISTRY_URL, PRESS_URL}
        assert fact["quote"]


def test_events_fit_the_contract_and_the_skeptic_flags_m2(deal):
    result = run_investigation(deal, clients=Clients("deal_001", live=False))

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
    result = run_investigation(deal, emit=seen.append, clients=Clients("deal_001", live=False))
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
    saved_llm = json.loads((SOURCES_DIR / "deal_001" / "llm.json").read_text())
    saved_pages = json.loads((SOURCES_DIR / "deal_001" / "sources.json").read_text())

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
