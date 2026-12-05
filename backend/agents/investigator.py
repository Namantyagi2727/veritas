"""Investigator: finds the sources for a deal (official records first) and reads them."""
from __future__ import annotations

from collections import Counter

from backend.agents.clients import Clients, NotSaved
from backend.agents.sources import KIND_LABEL, Source, classify, official_hosts

LANE = "investigator"


def searches(deal: dict):
    """(name, query, domains) for each search: one aimed at official records, one per claim."""
    seller = deal["seller"]["name"]
    yield "registry", f"{seller} {deal['title']} clinical trial registry record", official_hosts()
    for milestone in deal["milestones"]:
        yield milestone["id"], f"{seller} {milestone['claim_text']}", None


def find_sources(deal: dict, clients: Clients, emit) -> list[Source]:
    emit(LANE, "info", "Searching official registries and public sources.")
    hits: dict[str, dict] = {}
    for name, query, domains in searches(deal):
        try:
            found = clients.search(name, query, domains)
        except NotSaved:
            emit(LANE, "warn", f"No search results available for {name}.")
            continue
        for hit in found:
            hits.setdefault(hit["url"], hit)

    sources = []
    for url, hit in hits.items():
        try:
            page = clients.fetch(url)
        except NotSaved:
            emit(LANE, "warn", f"Could not read {url}.")
            continue
        sources.append(Source(id=page["id"], url=url, title=page.get("title") or hit["title"],
                              text=page["text"], fetched_at=page["fetched_at"],
                              kind=classify(url)))

    counts = Counter(source.kind for source in sources)
    found = ", ".join(f"{n} {KIND_LABEL[kind]}" for kind, n in counts.items()) or "nothing"
    emit(LANE, "info" if sources else "warn", f"Sources found: {found}.")
    return sources
