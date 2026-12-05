"""Replay: the engine re-run on the stored evidence snapshot gives the same dollars."""
import json

import pytest
from fastapi.testclient import TestClient

from backend import audit, db, events, replay
from backend.app import app
from backend.payout import api as payout_api
from backend.payout import ledger
from backend.tests.test_api import M1_PROPOSAL, NOW, investigate


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(events, "EVENT_DELAY_S", 0)
    monkeypatch.setattr(events, "POLL_S", 0.01)
    monkeypatch.setattr(db, "_store", db.MemoryStore())
    monkeypatch.setattr(payout_api, "now", lambda: NOW)
    monkeypatch.setattr(replay, "get_evidence_store", lambda: replay.LocalStore(tmp_path))
    events._runs.clear()
    app.state.kill_switch = False
    return TestClient(app, raise_server_exceptions=False)


def test_replay_before_any_check_is_refused(client):
    r = client.post("/deals/deal_001/replay")
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_investigated"


def test_unknown_deal_is_not_found(client):
    assert client.post("/deals/nope/replay").status_code == 404


def test_replay_gives_the_same_dollars_from_the_stored_snapshot(client, tmp_path):
    investigate(client)
    client.get("/deals/deal_001/verdicts")
    first = client.post("/deals/deal_001/replay").json()
    assert set(first) == {"deal_id", "evidence", "proposals", "matches_original"}
    assert first["evidence"]["store"] == "local" and len(first["evidence"]["sha256"]) == 64
    assert first["proposals"] == [M1_PROPOSAL] and first["matches_original"] is True
    again = client.post("/deals/deal_001/replay").json()
    assert again == first                                     # same snapshot, same hash, same dollars
    stored = list(tmp_path.rglob("*.json"))
    assert len(stored) == 1                                   # written once
    events_ = [e for e in audit.events_for("deal_001") if e["type"] == "replay_checked"]
    assert len(events_) == 2 and events_[-1]["payload"]["matches_original"] is True


def test_a_changed_snapshot_does_not_match(client, tmp_path):
    investigate(client)
    client.post("/deals/deal_001/replay")
    path = next(tmp_path.rglob("*.json"))
    snap = json.loads(path.read_bytes())
    snap["terms"]["milestones"][0]["share_pct"] = 10          # someone edits the stored terms
    path.write_bytes(replay.canonical(snap))
    r = client.post("/deals/deal_001/replay").json()
    assert r["matches_original"] is False
    assert r["proposals"][0]["amount_usd"] == 50000           # the edit changes the dollars, and it shows


class FakeDisk:
    """Stands in for archil.get_disk(): the documented put_object / get_object calls."""
    def __init__(self):
        self.objects = {}

    def put_object(self, key, data, content_type=None):
        self.objects[key] = data if isinstance(data, bytes) else data.encode()

    def get_object(self, key):
        if key not in self.objects:
            raise KeyError(key)
        return self.objects[key]


def test_archil_store_is_used_when_configured(client, monkeypatch):
    import sys
    import types
    disk = FakeDisk()
    fake = types.SimpleNamespace(configure=lambda **kw: None, get_disk=lambda disk_id: disk)
    monkeypatch.setitem(sys.modules, "archil", fake)
    monkeypatch.setenv("ARCHIL_API_KEY", "test")
    monkeypatch.setenv("ARCHIL_DISK_ID", "dsk-test")
    monkeypatch.setattr(replay, "get_evidence_store", replay.__dict__["_real_get_evidence_store"])
    investigate(client)
    r = client.post("/deals/deal_001/replay").json()
    assert r["evidence"]["store"] == "archil" and r["evidence"]["disk_id"] == "dsk-test"
    assert r["matches_original"] is True and list(disk.objects) == [next(iter(disk.objects))]
    assert next(iter(disk.objects)).startswith("evidence/deal_001/")


def test_without_the_archil_package_it_falls_back_to_local(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "archil", None)       # import archil -> ImportError
    monkeypatch.setenv("ARCHIL_API_KEY", "test")
    monkeypatch.setenv("ARCHIL_DISK_ID", "dsk-test")
    assert replay.get_evidence_store().kind == "local"


def test_replay_never_pays_or_approves(client):
    from backend.payout import ledger
    investigate(client)
    before = ledger.sent("deal_001")
    client.post("/deals/deal_001/replay")
    client.post("/deals/deal_001/replay")
    assert ledger.sent("deal_001") == before
    types_ = {e["type"] for e in audit.events_for("deal_001")}
    assert not types_ & {"payout_approved", "payout_sent", "payout_blocked"}


def test_the_backend_does_not_import_archil_until_it_is_configured():
    import subprocess
    import sys
    code = ("import os, sys; os.environ['MONGODB_URI']=''; os.environ.pop('ARCHIL_API_KEY', None); "
            "sys.modules['archil'] = None; import backend.app; from backend import replay; "
            "assert replay.get_evidence_store().kind == 'local'; print('ok')")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert out.stdout.strip().endswith("ok"), out.stderr


def test_a_bad_archil_key_or_disk_falls_back_to_local(monkeypatch):
    import sys
    import types

    def refuse(**kwargs):
        raise RuntimeError("401 from the service: secret detail")
    monkeypatch.setitem(sys.modules, "archil", types.SimpleNamespace(configure=refuse, get_disk=lambda disk_id: None))
    monkeypatch.setenv("ARCHIL_API_KEY", "wrong")
    monkeypatch.setenv("ARCHIL_DISK_ID", "dsk-test")
    assert replay.__dict__["_real_get_evidence_store"]().kind == "local"
def _last_ledger_check():
    return [e for e in audit.events_for("deal_001") if e["type"] == "replay_checked"][-1]["payload"]["ledger_check"]


def test_replay_checks_the_ledger_row_against_the_recomputed_payout(client):
    investigate(client)
    client.post("/deals/deal_001/payouts/propose")
    assert client.post("/payouts/prop_deal_001_m1/approve", json={"approved_by": "investor_001"}).status_code == 200
    r = client.post("/deals/deal_001/replay").json()
    assert set(r) == {"deal_id", "evidence", "proposals", "matches_original"}   # response unchanged
    check = _last_ledger_check()
    assert check == {"rows": [{"proposal_id": "prop_deal_001_m1", "amount_usd": 200000, "matches": True}],
                     "all_match": True}


def test_a_ledger_row_that_differs_from_the_evidence_is_flagged(client, monkeypatch):
    investigate(client)
    client.post("/deals/deal_001/payouts/propose")
    client.post("/payouts/prop_deal_001_m1/approve", json={"approved_by": "investor_001"})
    edited = [{**row, "amount_usd": 999999} for row in ledger.sent("deal_001")]  # edited by hand
    monkeypatch.setattr(ledger, "sent", lambda deal_id: edited)
    client.post("/deals/deal_001/replay")
    check = _last_ledger_check()
    assert check["all_match"] is False and check["rows"][0]["matches"] is False


def test_replay_with_nothing_paid_has_an_empty_ledger_check(client):
    investigate(client)
    client.post("/deals/deal_001/replay")
    assert _last_ledger_check() == {"rows": [], "all_match": True}
