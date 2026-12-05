"""Skeptic: looks for the strongest reason not to accept each claim yet.

Two parts. A model reads the sources for passages that contradict a claim or show it is not
established. Then fixed code checks where the support for each claim comes from: a claim backed
only by the company's own press release, or by a second-hand source, is flagged.
"""
from __future__ import annotations

from backend.agents.clients import Clients, NotSaved
from backend.agents.facts import RULES, claims_block, listed, make_fact
from backend.agents.sources import KIND_LABEL, OFFICIAL_KINDS, Source

LANE = "skeptic"

PROMPT = """\
You are the skeptic for an investor. A company claims the milestones below are met. Find, in \
the documents, the strongest reason NOT to accept each claim yet.

For each claim, pick the one passage that best challenges it:
- status "not_met": the document states the claim is not true.
- status "unknown": the document shows the claim is not established there (for example: no \
results posted, study still ongoing, endpoint not reported).
Prefer official registries and regulators over the company's own statements. If no document \
challenges a claim, leave that claim out.

Rules:
{rules}

Return JSON only, in this shape:
{{"challenges": [{{"milestone_id": "m2", "source_id": "<document id>", "status": "unknown", \
"quote": "..."}}]}}

Claims:
{claims}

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


def challenge(deal: dict, sources: list[Source], facts: list[dict], clients: Clients,
              emit) -> list[dict]:
    challenges = []
    if sources:
        documents = "\n".join(DOCUMENT.format(id=s.id, kind=s.kind, url=s.url, title=s.title,
                                              text=s.text) for s in sources)
        prompt = PROMPT.format(rules=RULES, claims=claims_block(deal), documents=documents)
        try:
            answer = clients.generate("skeptic", prompt)
        except NotSaved:
            emit(LANE, "warn", "No skeptic reading available; checking the sources by rule only.")
            answer = {}
        by_id = {source.id: source for source in sources}
        for item in listed(answer, "challenges"):
            source = by_id.get(item.get("source_id")) if isinstance(item, dict) else None
            if source is None:
                emit(LANE, "block", "Dropped a challenge that cites a document we do not have.")
                continue
            if item.get("status") == "met":
                continue  # support is the extractor's job; the skeptic only challenges
            fact = make_fact(deal, source, item, "skeptic", emit, LANE)
            if fact:
                challenges.append(fact)

    for milestone in deal["milestones"]:
        emit(LANE, *_support_check(milestone["id"], facts + challenges))
    return challenges


def _support_check(milestone_id: str, facts: list[dict]) -> tuple[str, str]:
    """(level, message) for one claim, from where its facts come from."""
    mine = [fact for fact in facts if fact["milestone_id"] == milestone_id]
    official = [fact for fact in mine if fact["source_kind"] in OFFICIAL_KINDS]
    contradiction = next((fact for fact in official if fact["status"] == "not_met"), None)
    supporters = [fact for fact in mine if fact["status"] == "met"]

    if contradiction:
        return "block", (f"{milestone_id}: an official record contradicts this claim: "
                         f"\"{contradiction['quote']}\"")
    if any(fact["status"] == "met" for fact in official):
        return "info", f"{milestone_id}: an official record supports this claim."
    if supporters:
        kinds = sorted({KIND_LABEL[fact["source_kind"]] for fact in supporters})
        gap = next((f" The official record says: \"{fact['quote']}\"" for fact in official), "")
        return "warn", (f"{milestone_id}: the only support for this claim is a "
                        f"{' and a '.join(kinds)}; no official record confirms it.{gap}")
    return "warn", f"{milestone_id}: no source supports this claim."
