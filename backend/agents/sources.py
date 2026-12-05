"""Sources and their kind. The kind comes from the URL, by code; a model never sets it.

Which domains are official is Eli's rule, read from policy/terms.json: https only, and the host
must be a listed domain or a subdomain of one.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

TERMS_PATH = Path(__file__).resolve().parents[2] / "policy" / "terms.json"

OFFICIAL_KINDS = {"official_registry", "regulator"}
KIND_LABEL = {
    "official_registry": "official registry record",
    "regulator": "regulator record",
    "company_pr": "company press release",
    "secondary": "second-hand source",
}
# Neither kind below is ever proof; the split only decides how a source is described.
PR_WIRES = ("prnewswire.com", "businesswire.com", "globenewswire.com")
COMPANY_HOST_LABELS = {"investorrelations", "investors", "investor", "ir", "press", "newsroom"}
COMPANY_PATH_MARKS = ("press-release", "news-release")


def load_terms(deal_id: str) -> dict | None:
    """The term sheet for a deal, or None when policy/terms.json is not about this deal."""
    try:
        terms = json.loads(TERMS_PATH.read_text())
    except (OSError, ValueError):
        return None
    return terms if isinstance(terms, dict) and terms.get("deal_id") == deal_id else None


def _official_domains() -> dict[str, str]:
    try:
        return dict(json.loads(TERMS_PATH.read_text())["sources"]["official_domains"])
    except (OSError, ValueError, KeyError, TypeError):
        return {"clinicaltrials.gov": "official_registry"}


OFFICIAL_DOMAINS = _official_domains()


@dataclass(frozen=True)
class Source:
    id: str
    url: str
    title: str
    text: str
    fetched_at: str
    kind: str
    sha256: str = ""            # of the content as fetched
    record: dict | None = None  # the full registry record, for field checks by code


def _within(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def classify(url: str) -> str:
    try:
        parts = urlparse(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return "secondary"
    if parts.scheme == "https":
        for domain, kind in OFFICIAL_DOMAINS.items():
            if _within(host, domain):
                return kind
    if (any(_within(host, wire) for wire in PR_WIRES)
            or host.split(".")[0] in COMPANY_HOST_LABELS
            or any(mark in parts.path for mark in COMPANY_PATH_MARKS)):
        return "company_pr"
    return "secondary"
