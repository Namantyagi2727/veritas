"""Replay: re-run the payout engine on a stored evidence snapshot. Code steps only, never the agents.

The first replay of an investigation writes one snapshot of exactly what the engine used:
the term sheet, the facts that passed the boundary, the registry record as read, the time of
evaluation and the proposals computed then. Every replay reads the snapshot back from the
store, checks its sha256, runs the engine again on it (at the stored time) and compares the
proposals. Same facts in must give the same dollars out.

Replay only reads and recomputes: it never writes to the ledger and never approves. The record
comes from investigations.registry_source(run, terms) and the verdicts from engine.verdicts,
the same calls the live path makes, so the same record and staleness rules apply.

Stores: "archil" when ARCHIL_API_KEY and ARCHIL_DISK_ID are set and the archil package is
installed; otherwise "local" (a folder). The Archil store uses the SDK calls documented at
docs.archil.com (configure, get_disk, put_object, get_object).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter

from backend import audit, investigations
from backend.db import get_store
from backend.errors import ApiError
from backend.payout import engine
from backend.payout import api as payout_api
from backend.payout import ledger
from backend.payout.api import terms_for

router = APIRouter()
ROOT = Path(__file__).resolve().parents[1]


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class LocalStore:
    kind = "local"

    def __init__(self, root: Path | None = None):
        self.root = Path(root or os.environ.get("EVIDENCE_DIR") or ROOT / ".evidence")
        self.disk_id = ""

    def put(self, key: str, data: bytes) -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():          # write once: a snapshot is never overwritten
            return
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)

    def get(self, key: str) -> bytes | None:
        path = self.root / key
        return path.read_bytes() if path.exists() else None


class ArchilStore:
    """Evidence snapshots on an Archil disk. Write-once like the local store."""
    kind = "archil"

    def __init__(self, disk_id: str, api_key: str, region: str):
        import archil  # optional dependency: only needed when Archil is configured
        archil.configure(api_key=api_key, region=region)
        self.disk = archil.get_disk(disk_id)
        self.disk_id = disk_id

    def put(self, key: str, data: bytes) -> None:
        if self.get(key) is None:
            self.disk.put_object(f"evidence/{key}", data, "application/json")

    def get(self, key: str) -> bytes | None:
        try:
            data = self.disk.get_object(f"evidence/{key}")
        except Exception:  # the SDK's not-found error; any failure reads as "not stored"
            return None
        return data.encode() if isinstance(data, str) else bytes(data)


def get_evidence_store():
    key, disk = os.environ.get("ARCHIL_API_KEY"), os.environ.get("ARCHIL_DISK_ID")
    if key and disk:
        try:
            return ArchilStore(disk, key, os.environ.get("ARCHIL_REGION", "aws-us-east-1"))
        except Exception:  # no SDK, or a bad key, disk id or region: use the local folder
            pass
    return LocalStore()


def _key(deal_id: str, run_id: str) -> str:
    return f"{deal_id}/{run_id}.json"


def snapshot(deal_id: str, store=None) -> tuple[str, str]:
    """Write the snapshot for the deal's latest investigation if it is not stored yet.
    Returns (key, sha256 of the stored bytes)."""
    store = store or get_evidence_store()
    run = investigations.latest(deal_id)
    if run is None:
        raise ApiError(409, "not_investigated", "Check the claims first; there is nothing to replay yet.")
    key = _key(deal_id, run["run_id"])
    recorded = get_store().find("evidence_snapshots", {"deal_id": deal_id, "run_id": run["run_id"]})
    if recorded:                # the hash taken when the snapshot was written, kept apart from it
        return key, recorded[0]["sha256"]
    data = store.get(key)
    if data is None:
        terms = terms_for(deal_id)
        registry = investigations.registry_source(run, terms)
        at = payout_api.now()           # the live path's clock, so staleness is judged the same way
        verdict_list, _ = engine.verdicts(terms, registry, run["facts"], at)
        snap = {"deal_id": deal_id, "run_id": run["run_id"], "evaluated_at": at.isoformat(),
                "terms": terms, "facts": run["facts"], "registry_source": registry,
                "proposals": engine.proposals(terms, verdict_list)}
        store.put(key, canonical(snap))
        data = store.get(key)
    sha = hashlib.sha256(data).hexdigest()
    get_store().insert("evidence_snapshots", {"deal_id": deal_id, "run_id": run["run_id"], "key": key,
                                              "store": store.kind, "disk_id": store.disk_id, "sha256": sha})
    return key, sha


def replay(deal_id: str, store=None) -> dict:
    store = store or get_evidence_store()
    investigations.find_deal(deal_id)
    key, first_sha = snapshot(deal_id, store)
    data = store.get(key)                       # read back from the store, never from memory
    if data is None:
        raise ApiError(409, "evidence_missing", "The stored evidence snapshot could not be read.")
    sha = hashlib.sha256(data).hexdigest()
    snap = json.loads(data)
    at = datetime.fromisoformat(snap["evaluated_at"])
    verdict_list, _ = engine.verdicts(snap["terms"], snap["registry_source"], snap["facts"], at)
    proposals = engine.proposals(snap["terms"], verdict_list)
    matches = sha == first_sha and proposals == snap["proposals"]
    result = {"deal_id": deal_id, "evidence": {"store": store.kind, "disk_id": store.disk_id, "sha256": sha},
              "proposals": proposals, "matches_original": matches}
    audit.append(deal_id, "code:payout", "replay_checked",
                 {"run_id": snap["run_id"], "evidence": result["evidence"], "matches_original": matches,
                  "proposal_ids": [p["id"] for p in proposals],
                  "ledger_check": ledger_check(deal_id, proposals)})
    return result


def ledger_check(deal_id: str, proposals: list[dict]) -> dict:
    """Each payout already in the sandbox ledger, compared with what the engine recomputes from
    the stored evidence: same proposal, same amount, same payee. Read only."""
    by_id = {p["id"]: p for p in proposals}
    rows = []
    for row in ledger.sent(deal_id):
        proposal = by_id.get(row.get("proposal_id"))
        same = (proposal is not None and row.get("amount_usd") == proposal["amount_usd"]
                and row.get("payee_account_id") == proposal["payee_account_id"])
        rows.append({"proposal_id": row.get("proposal_id"), "amount_usd": row.get("amount_usd"),
                     "matches": same})
    return {"rows": rows, "all_match": all(r["matches"] for r in rows)}


@router.post("/deals/{deal_id}/replay")
def replay_endpoint(deal_id: str):
    return replay(deal_id)


_real_get_evidence_store = get_evidence_store  # kept for tests that patch the store
