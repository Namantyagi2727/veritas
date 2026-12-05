"""Extractor A: reads one source at a time and reports what it states about each claim."""
from __future__ import annotations

from backend.agents.clients import Clients, NotSaved
from backend.agents.facts import RULES, claims_block, listed, make_fact
from backend.agents.sources import KIND_LABEL, Source

LANE = "extractor_a"

PROMPT = """\
You read one document for an investor and report what it states about each claim below.

Rules:
- status is "met" (the document states the claim is true), "not_met" (the document states it \
is not true) or "unknown" (the document does not say).
{rules}

Return JSON only, in this shape:
{{"findings": [{{"milestone_id": "m1", "status": "met", "quote": "..."}}]}}

Claims:
{claims}

Document (url: {url}, title: {title}):
<<<
{text}
>>>
"""


def extract(deal: dict, sources: list[Source], clients: Clients, emit) -> list[dict]:
    facts = []
    for source in sources:
        prompt = PROMPT.format(rules=RULES, claims=claims_block(deal), url=source.url,
                               title=source.title, text=source.text)
        try:
            answer = clients.generate(f"extractor_a:{source.id}", prompt)
        except NotSaved:
            emit(LANE, "warn", f"No reading available for {source.title}.")
            continue
        for finding in listed(answer, "findings"):
            if isinstance(finding, dict) and finding.get("status") == "unknown":
                continue  # "this source does not say" is not evidence; the skeptic reports gaps
            fact = make_fact(deal, source, finding, "A", emit, LANE)
            if fact:
                facts.append(fact)
                emit(LANE, "info", f"{fact['milestone_id']}: {KIND_LABEL[source.kind]} states "
                                   f"{fact['status'].replace('_', ' ')}: \"{fact['quote']}\"")
    return facts
