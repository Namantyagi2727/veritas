"""Extractor A: reads one source at a time and reports what it shows about each milestone."""
from __future__ import annotations

from backend.agents.clients import Clients, NotSaved
from backend.agents.facts import RULES, answer_schema, brief, listed, make_fact, milestones_block
from backend.agents.sources import KIND_LABEL, Source

LANE = "extractor_a"

PROMPT = """\
You read one document for an investor and report what it shows about each milestone below.

Rules:
- status is "met" (the document shows the milestone is met), "not_met" (the document shows it \
is not met) or "unknown" (the document does not show either). Where a term sheet check is \
given, apply that check to this document's fields.
- Give one finding per milestone. Where a milestone lists "fields to quote": if the whole \
check passes, give one "met" finding for EACH listed field, quoting that field's whole line; \
if the check fails, give "not_met" findings only for the field or fields that fail it.
{rules}

Return JSON only, in this shape:
{{"findings": [{{"milestone_id": "m1", "status": "met", "quote": "..."}}]}}

Milestones:
{milestones}

Document (url: {url}, title: {title}):
<<<
{text}
>>>
"""


def extract(deal: dict, terms: dict | None, sources: list[Source], clients: Clients,
            emit) -> list[dict]:
    facts = []
    for source in sources:
        prompt = PROMPT.format(rules=RULES, milestones=milestones_block(deal, terms),
                               url=source.url, title=source.title, text=source.text)
        try:
            answer = clients.generate(f"extractor_a:{source.id}", prompt, answer_schema(
                "findings", deal, ["met", "not_met", "unknown"]))
        except NotSaved:
            emit(LANE, "warn", f"No reading available for {source.title}.")
            continue
        for finding in listed(answer, "findings"):
            if isinstance(finding, dict) and finding.get("status") == "unknown":
                continue  # "this source does not say" is not evidence; the skeptic reports gaps
            fact = make_fact(deal, source, finding, "A", emit, LANE)
            if fact:
                facts.append(fact)
                emit(LANE, "info", f"{fact['milestone_id']}: {KIND_LABEL[source.kind]} shows "
                                   f"{fact['status'].replace('_', ' ')}: {brief(fact['quote'])}")
    return facts
