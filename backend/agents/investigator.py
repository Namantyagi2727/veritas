"""Investigator: reads the official record the term sheet names, then searches for other sources."""
from __future__ import annotations

from collections import Counter
from urllib.parse import urlparse

from backend.agents import registry
from backend.agents.clients import Clients, NotSaved
from backend.agents.sources import KIND_LABEL, OFFICIAL_DOMAINS, OFFICIAL_KINDS, Source, classify

LANE = "investigator"
MAX_SOURCES = 4  # each source costs one model call


def searches(deal: dict, terms: dict | None):
    """(name, query, domains) for each search: one limited to official sites, one per milestone."""
    record = (terms or {}).get("registry_record") or {}
    subject = " ".join(filter(None, [record.get("trial"), record.get("nct_id")])) or deal["title"]
    yield "official", f"{subject} trial results", list(OFFICIAL_DOMAINS)
    for milestone in deal["milestones"]:
        yield milestone["id"], f"{subject} {milestone['description']}", None


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower() or url
    except ValueError:
        return url


def search_hits_line(urls: list[str]) -> str:
    """What the searches returned, as found: each host once, and whether it can ever be proof."""
    tagged = dict.fromkeys(
        f"{_host(url)} ({'official' if classify(url) in OFFICIAL_KINDS else 'lead only'})"
        for url in urls)
    return f"Search hits: {', '.join(tagged) or 'none'}. Search limited to official domains for proof."


def find_sources(deal: dict, terms: dict | None, clients: Clients, emit) -> list[Source]:
    emit(LANE, "info", "Reading the official record and searching public sources.")
    titles: dict[str, str] = {}
    record_url = ((terms or {}).get("registry_record") or {}).get("api")
    if record_url:
        titles[record_url] = "Official registry record"
    hit_urls: list[str] = []
    for name, query, domains in searches(deal, terms):
        try:
            hits = clients.search(name, query, domains)
        except NotSaved:
            emit(LANE, "warn", f"No search results available for {name}.")
            continue
        for hit in hits:
            hit_urls.append(hit["url"])  # as the search gave it, before the registry mapping
            # a registry study page and its API record are the same source: read it once
            titles.setdefault(registry.api_url_for(hit["url"]) or hit["url"], hit["title"])
    emit(LANE, "info", search_hits_line(hit_urls))

    sources = []
    for url, title in list(titles.items())[:MAX_SOURCES]:
        try:
            page = clients.fetch(url)
        except NotSaved:
            emit(LANE, "warn", f"Could not read {url}.")
            continue
        sources.append(Source(id=page["id"], url=url, title=page.get("title") or title,
                              text=page["text"], fetched_at=page["fetched_at"],
                              kind=classify(url), sha256=page.get("sha256", ""),
                              record=page.get("record")))

    counts = Counter(source.kind for source in sources)
    found = ", ".join(f"{n} {KIND_LABEL[kind]}" for kind, n in counts.items()) or "nothing"
    emit(LANE, "info" if sources else "warn", f"Sources read: {found}.")
    return sources
