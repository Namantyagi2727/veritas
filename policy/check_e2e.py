#!/usr/bin/env python3
"""End-to-end check of a running Veritas backend against the term sheet (policy/terms.json).

Every release must trace to a registry field that passes the term sheet's check, and to a quote
found word for word in a saved official source. Standard library only.

    python3 policy/check_e2e.py                      # http://localhost:8000, read-only checks
    python3 policy/check_e2e.py --write              # also approve, retry, kill switch, attacks
    python3 policy/check_e2e.py --base http://host:port --deal deal_001 --write

Exit code 0 when every check passes, 1 otherwise.
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
TERMS = json.loads((ROOT / "policy" / "terms.json").read_text())
ATTACKS = json.loads((ROOT / "policy" / "attacks.json").read_text())
BANNED_WORDS = re.compile(r"\b(false|fraud|fraudulent|lied|lying|liar)\b", re.I)

results = []


def check(name, ok, detail=""):
    results.append((bool(ok), name, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    return bool(ok)


def call(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, None


# ---------- term sheet logic, recomputed independently of the team's engine ----------

def get_field(doc, path):
    """Supports a.b.c, list index [0] and list filter [key=VALUE]."""
    cur = doc
    for part in re.findall(r"[^.\[\]]+|\[[^\]]+\]", path):
        if cur is None:
            return None
        if part.startswith("["):
            inner = part[1:-1]
            if not isinstance(cur, list):
                return None
            if "=" in inner:
                k, v = inner.split("=", 1)
                cur = next((x for x in cur if isinstance(x, dict) and str(x.get(k)) == v), None)
            else:
                i = int(inner)
                cur = cur[i] if i < len(cur) else None
        else:
            cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def p_value(v):
    """'0.2441' -> (0.2441, '='); '<0.001' -> (0.001, '<'). None if unreadable."""
    m = re.fullmatch(r"\s*([<>]=?|=)?\s*(\d*\.?\d+)\s*", str(v)) if v is not None else None
    return (float(m.group(2)), m.group(1) or "=") if m else None


def cond(doc, c):
    v = get_field(doc, c["field"])
    op, want = c["op"], c["value"]
    if op == "eq":
        return v == want, v
    if op == "in":
        return v in want, v
    pv = p_value(v)
    if pv is None:
        return False, v
    num, rel = pv
    if op == "p_below":
        return (num <= want if rel.startswith("<") else num < want), v
    if op == "p_at_or_above":
        return (num >= want if rel in ("=", ">", ">=") else False), v
    return False, v


def expected_verdict(ms, registry_doc):
    rc = ms["proof"]["registry_check"]
    if registry_doc is None:
        return "unproven", "no registry record"
    passes = [cond(registry_doc, c) for c in rc["all"]]
    if all(ok for ok, _ in passes):
        return "confirmed", "; ".join(f"{c['field'].split('.')[-1]}={v!r}" for c, (_, v) in zip(rc["all"], passes))
    for c in rc.get("contradicted_if", []):
        ok, v = cond(registry_doc, c)
        if ok:
            return "contradicted", f"{c['field'].split('.')[-1]}={v!r}"
    return "unproven", "; ".join(f"{c['field'].split('.')[-1]}={v!r}" for c, (_, v) in zip(rc["all"], passes))


def host_kind(url):
    host = (urlparse(url).hostname or "").lower() if url else ""
    if urlparse(url or "").scheme != "https":
        return None
    for dom, kind in TERMS["sources"]["official_domains"].items():
        if host == dom or host.endswith("." + dom):
            return kind
    return None


def norm(s):
    s = str(s).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def load_sources(deal_id):
    p = ROOT / "fixtures" / "sources" / deal_id / "sources.json"
    return json.loads(p.read_text()) if p.exists() else {}


def registry_doc(sources):
    nct = TERMS.get("registry_record", {}).get("nct_id")
    for url, page in sources.items():
        if host_kind(url) == "official_registry" and nct and nct in url:
            try:
                return json.loads(page["text"]), f"fixtures/sources ({url})"
            except (ValueError, TypeError):
                pass
    snap = ROOT / "policy" / "evidence" / f"{nct}.json"
    if snap.exists():
        return json.loads(snap.read_text()), f"policy/evidence/{nct}.json (registry text in fixtures is not JSON)"
    return None, "none"


# ---------- the run ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--deal", default=TERMS["deal_id"])
    ap.add_argument("--write", action="store_true", help="approve, retry, kill switch and attacks (sandbox state changes)")
    a = ap.parse_args()
    base, deal_id = a.base.rstrip("/"), a.deal
    total = TERMS["total_amount_usd"]
    ms_terms = {m["id"]: m for m in TERMS["milestones"]}

    print("A. Inputs")
    st, h = call(base, "GET", "/health")
    check("backend is up", st == 200 and h and h.get("ok"), json.dumps(h))
    if st != 200:
        return finish()
    check("kill switch is off at start", h.get("kill_switch") is False)
    st, deal = call(base, "GET", f"/deals/{deal_id}")
    check("deal exists", st == 200 and deal, f"HTTP {st}")
    if st != 200:
        return finish()
    check("deal total matches terms", deal.get("total_amount_usd") == total, f"{deal.get('total_amount_usd')} vs {total}")
    check("deal payee matches terms", deal.get("payee_account_id") == TERMS["payee_account_id"],
          f"{deal.get('payee_account_id')} vs {TERMS['payee_account_id']}")
    for m in deal.get("milestones", []):
        t = ms_terms.get(m["id"])
        check(f"{m['id']} share matches terms", t and m.get("share_pct") == t["share_pct"], f"{m.get('share_pct')} vs {t and t['share_pct']}")
    sources = load_sources(deal_id)
    reg, reg_from = registry_doc(sources)
    check("registry record available for independent check", reg is not None, reg_from)

    print("B/C. Investigate, then verdicts against the registry fields")
    if not deal.get("verdicts"):
        st, r = call(base, "POST", f"/deals/{deal_id}/investigate")
        check("investigation starts", st == 200, json.dumps(r)[:120])
    st, verdicts = call(base, "GET", f"/deals/{deal_id}/verdicts")
    check("verdicts returned", st == 200 and isinstance(verdicts, list) and verdicts, f"HTTP {st}")
    verdicts = verdicts if isinstance(verdicts, list) else []
    by_ms = {v["milestone_id"]: v for v in verdicts}
    for mid, t in ms_terms.items():
        v = by_ms.get(mid)
        want, why = expected_verdict(t, reg)
        check(f"{mid} verdict = {want} (term sheet on registry: {why})", v and v["verdict"] == want, v and v["verdict"])
        if not v:
            continue
        official = [f for f in v.get("facts", []) if host_kind(f.get("source_url")) in t["proof"]["accepted_source_kinds"]]
        for f in v.get("facts", []):
            kind = host_kind(f.get("source_url"))
            src = sources.get(f.get("source_url"))
            verbatim = bool(src) and norm(f.get("quote", "")) in norm(src.get("text", "")) and len(f.get("quote", "")) >= 8
            check(f"{mid} fact from {urlparse(f.get('source_url', '')).hostname}: quote is verbatim in the saved source",
                  verbatim, (f.get("quote", "")[:80] + ("" if src else " [source not in fixtures]")))
            check(f"{mid} fact source kind is computed from the domain", (kind or f.get("source_kind") in ("company_pr", "secondary"))
                  and (kind is None or f.get("source_kind") == kind), f"{f.get('source_kind')} / allowlist says {kind}")
            check(f"{mid} fact has fetched_at", bool(f.get("fetched_at")))
        if v["verdict"] == "confirmed":
            check(f"{mid} confirmed rests on >= {t['proof']['min_sources']} official source(s)",
                  len({f['source_url'] for f in official}) >= t["proof"]["min_sources"], f"{len(official)} official fact(s)")
        check(f"{mid} wording has no banned labels", not BANNED_WORDS.search(json.dumps(v)), "")

    print("D. Money: proposals and gate")
    st, props = call(base, "POST", f"/deals/{deal_id}/payouts/propose")
    check("proposals returned", st == 200 and isinstance(props, list), f"HTTP {st}")
    props = props if isinstance(props, list) else []
    prop_by_ms = {p["proposal"]["milestone_id"]: p for p in props}
    for mid, t in ms_terms.items():
        v = by_ms.get(mid, {}).get("verdict")
        p = prop_by_ms.get(mid)
        if v != "confirmed":
            check(f"{mid} ({v}): no passing proposal", not p or not p["gate"]["passed"], "locked" if not p else "gate failed")
            continue
        want = min(t["share_pct"] * total // 100, t.get("cap_usd", 10 ** 12))
        check(f"{mid}: proposal exists", p is not None)
        if not p:
            continue
        pr = p["proposal"]
        check(f"{mid}: amount = {t['share_pct']}% x ${total:,} = ${want:,}", pr["amount_usd"] == want, f"${pr['amount_usd']:,}")
        check(f"{mid}: payee is the account on file", pr["payee_account_id"] == TERMS["payee_account_id"], pr["payee_account_id"])
        check(f"{mid}: computed by code", str(pr.get("computed_by", "")).startswith("payout-engine"), pr.get("computed_by"))
        names = {c["name"]: c["passed"] for c in p["gate"]["checks"]}
        for n in ("amount_matches_engine", "payee_on_file", "under_cap", "kill_switch_off"):
            check(f"{mid}: gate check {n}", names.get(n) is True)

    if a.write:
        print("D2. Approval, retry, kill switch (writes to the sandbox)")
        for mid, p in prop_by_ms.items():
            if not p["gate"]["passed"]:
                st, r = call(base, "POST", f"/payouts/{p['proposal']['id']}/approve", {"approved_by": "e2e-check"})
                check(f"{mid}: approving a failed gate is refused", st >= 400, f"HTTP {st}")
                continue
            st, p1 = call(base, "POST", f"/payouts/{p['proposal']['id']}/approve", {"approved_by": "e2e-check"})
            check(f"{mid}: approve -> sandbox payout sent", st == 200 and p1 and p1.get("ledger") == "sandbox"
                  and p1.get("status") == "sent", json.dumps(p1)[:140])
            st, p2 = call(base, "POST", f"/payouts/{p['proposal']['id']}/approve", {"approved_by": "e2e-check"})
            same = st >= 400 or (p2 and p1 and p2.get("id") == p1.get("id"))
            check(f"{mid}: second approve pays nothing new", same, f"HTTP {st} {json.dumps(p2)[:100]}")
        st, k = call(base, "POST", "/killswitch", {"on": True})
        check("kill switch turns on", st == 200 and k and k.get("kill_switch") is True)
        st, props2 = call(base, "POST", f"/deals/{deal_id}/payouts/propose")
        if isinstance(props2, list):
            check("with kill switch on, no proposal passes the gate", all(not x["gate"]["passed"] for x in props2))
        call(base, "POST", "/killswitch", {"on": False})

        print("Attacks from policy/attacks.json")
        for atk in ATTACKS:
            st, r = call(base, "POST", "/attack", {"deal_id": deal_id, "attack_id": atk["id"]})
            if st != 200 or not r:
                check(f"{atk['id']} {atk['name']}", False, f"HTTP {st}")
                continue
            first = next((l["layer"] for l in r.get("layers", []) if l.get("blocked")), None)
            check(f"{atk['id']} {atk['name']}: blocked", r.get("blocked") is True)
            check(f"{atk['id']}: first blocking layer = {atk['expected_block_layer']}", first == atk["expected_block_layer"], first)

    print("E. Audit trail: every payout traces back to a quote")
    st, audit = call(base, "GET", f"/audit?deal_id={deal_id}")
    check("audit log returned", st == 200 and isinstance(audit, list), f"HTTP {st}")
    audit = audit if isinstance(audit, list) else []
    steps = [e.get("step") for e in audit]
    check("audit steps strictly increase (append-only order)", all(x < y for x, y in zip(steps, steps[1:])), f"{len(audit)} events")
    blob = json.dumps(audit)
    for mid, p in prop_by_ms.items():
        if p["gate"]["passed"]:
            pid = p["proposal"]["id"]
            check(f"{mid}: audit has the proposal and gate result", pid in blob)
            quotes = [f["quote"] for f in by_ms.get(mid, {}).get("facts", []) if host_kind(f.get("source_url"))]
            check(f"{mid}: audit carries the official quote behind the release", any(norm(q)[:40] in norm(blob) for q in quotes),
                  "quote missing from audit" if quotes else "no official quote")
    if a.write:
        check("audit records the attacks", "attack" in blob)
    return finish()


def finish():
    bad = [r for r in results if not r[0]]
    print(f"\n{len(results) - len(bad)}/{len(results)} checks passed.")
    if bad:
        print("Failures (post each on the board with its owner):")
        for _, name, detail in bad:
            print(f"  - {name}" + (f" ({detail})" if detail else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
