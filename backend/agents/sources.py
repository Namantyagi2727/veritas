"""Sources and their kind. The kind comes from the URL's host, by code; a model never sets it."""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

# A host counts when it is the listed host or a subdomain of it.
KIND_BY_HOST = {
    "clinicaltrials.gov": "official_registry",
    "clinicaltrialsregister.eu": "official_registry",
    "euclinicaltrials.eu": "official_registry",
    "trialsearch.who.int": "official_registry",
    "isrctn.com": "official_registry",
    "fda.gov": "regulator",
    "ema.europa.eu": "regulator",
    "sec.gov": "regulator",
    "prnewswire.com": "company_pr",
    "businesswire.com": "company_pr",
    "globenewswire.com": "company_pr",
    # Placeholder case in fixtures/sources/deal_001 (invented data); remove with it.
    "registry.example.org": "official_registry",
    "press.example.org": "company_pr",
}
OFFICIAL_KINDS = {"official_registry", "regulator"}
KIND_LABEL = {
    "official_registry": "official registry record",
    "regulator": "regulator record",
    "company_pr": "company press release",
    "secondary": "second-hand source",
}


@dataclass(frozen=True)
class Source:
    id: str
    url: str
    title: str
    text: str
    fetched_at: str
    kind: str


def classify(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return "secondary"
    for known, kind in KIND_BY_HOST.items():
        if host == known or host.endswith("." + known):
            return kind
    return "secondary"


def official_hosts() -> list[str]:
    return [host for host, kind in KIND_BY_HOST.items()
            if kind in OFFICIAL_KINDS and not host.endswith("example.org")]
