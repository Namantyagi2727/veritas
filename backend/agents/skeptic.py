"""Skeptic: looks for the strongest reason not to treat each milestone as met yet.

Two parts. A model reads the sources for passages that show a milestone is not met or not
established. Then fixed code checks where the support for each milestone comes from: support
that rests only on a company press release, or on a second-hand source, is flagged.
"""
from __future__ import annotations

from backend.agents.clients import Clients, NotSaved
from backend.agents.facts import RULES, answer_schema, brief, listed, make_fact, milestones_block
from backend.agents.sources import KIND_LABEL, OFFICIAL_KINDS, Source

LANE = "skeptic"

PROMPT = """\
You are the skeptic for an investor who pays only on proof. For each milestone below, find in \
the documents the strongest reason NOT to treat it as met yet.

For each milestone, pick the one passage that best challenges it:
- status "not_met": the document shows the milestone is not met. Where a term sheet check is \
given, apply that check to the document's fields.
- status "unknown": the document shows the milestone is not established there (for example: no \
results posted, study still ongoing, endpoint not reported).
Prefer official registries and regulators over other documents. If no document challenges a \
milestone, leave that milestone out.

Rules:
{rules}

Return JSON only, in this shape:
{{"challenges": [{{"milestone_id": "m2", "source_id": "<document id>", "status": "unknown", \
"quote": "..."}}]}}

Milestones:
{milestones}

Documents:
{documents}
"""

DOCUMENT = """\
--- document id: {id}
kind: {kind}
url: {url}
title: {title}
text:
<<<
{text}
>>>
"""


def challenge(deal: dict, terms: dict | None, sources: list[Source], facts: list[dict],
              clients: Clients, emit) -> list[dict]:
    challenges = []
    if sources:
        documents = "\n".join(DOCUMENT.format(id=s.id, kind=s.kind, url=s.url, title=s.title,
                                              text=s.text) for s in sources)
        prompt = PROMPT.format(rules=RULES, milestones=milestones_block(deal, terms),
                               documents=documents)
        try:
            answer = clients.generate("skeptic", prompt, answer_schema(
                "challenges", deal, ["not_met", "unknown"], [s.id for s in sources]))
        except NotSaved:
            emit(LANE, "warn", "No skeptic reading available; checking the sources by rule only.")
            answer = {}
        by_id = {source.id: source for source in sources}
        for item in listed(answer, "challenges"):
            cited = item.get("source_id") if isinstance(item, dict) else None
            source = by_id.get(cited) if isinstance(cited, str) else None
            if source is None:
                emit(LANE, "block", "Dropped a challenge that cites a document we do not have.")
                continue
            if item.get("status") == "met":
                continue  # support is the extractor's job; the skeptic only challenges
            fact = make_fact(deal, source, item, "skeptic", emit, LANE)
            same = ("milestone_id", "status", "quote", "source_url")
            if fact and not any(all(fact[key] == known[key] for key in same)
                                for known in facts + challenges):
                challenges.append(fact)  # a passage the extractor already gave is not added twice

    deciding = {m["id"]: [c["field"] for c in ((m.get("proof") or {}).get("registry_check") or {})
                          .get("contradicted_if", [])]
                for m in (terms or {}).get("milestones", [])}
    for milestone in deal["milestones"]:
        emit(LANE, *_support_check(milestone["id"], facts + challenges,
                                   deciding.get(milestone["id"], [])))
    return challenges


def _support_check(milestone_id: str, facts: list[dict], deciding: list[str]) -> tuple[str, str]:
    """(level, message) for one milestone, from where its facts come from. `deciding` lists the
    registry fields the term sheet says contradict the milestone; a quote of one is shown first."""
    mine = [fact for fact in facts if fact["milestone_id"] == milestone_id]
    official = [fact for fact in mine if fact["source_kind"] in OFFICIAL_KINDS]
    against = [fact for fact in official if fact["status"] == "not_met"]
    not_met = next((fact for fact in against if fact["quote"].startswith(tuple(deciding))),
                   against[0] if against else None)
    supporters = [fact for fact in mine if fact["status"] == "met"]

    if not_met:
        return "block", (f"{milestone_id}: the official record shows this milestone is not met: "
                         f"{brief(not_met['quote'])}")
    if any(fact["status"] == "met" for fact in official):
        return "info", f"{milestone_id}: an official record supports this milestone."
    if supporters:
        kinds = sorted({KIND_LABEL[fact["source_kind"]] for fact in supporters})
        gap = next((f" The official record shows: {brief(fact['quote'])}" for fact in official), "")
        return "warn", (f"{milestone_id}: the only support for this milestone is a "
                        f"{' and a '.join(kinds)}; no official record confirms it.{gap}")
    return "warn", f"{milestone_id}: no source shows this milestone is met."
