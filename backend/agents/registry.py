"""ClinicalTrials.gov records, read from the registry's own API as JSON.

The agents see an excerpt of the record: the fields a milestone can depend on, one per line as
`field path: value`, with the same paths the term sheet's registry_check uses. A quote is then
a field and its value exactly as the registry reports them. The full record is kept beside the
excerpt for the code that checks fields against the term sheet.
"""
from __future__ import annotations

import json
import re

API_URL = "https://clinicaltrials.gov/api/v2/studies/{nct_id}"


def api_url_for(url: str) -> str | None:
    """The API URL for a clinicaltrials.gov study page or API link, else None."""
    match = re.match(r"https://(?:www\.)?clinicaltrials\.gov/(?:study|api/v2/studies)/"
                     r"(NCT\d{8})\b", url)
    return API_URL.format(nct_id=match.group(1)) if match else None


def _pick(source: dict, keys: tuple[str, ...]) -> dict:
    return {key: source[key] for key in keys if key in source}


def excerpt(study: dict) -> dict:
    """The fields a milestone can depend on, nested exactly as in the registry record."""
    protocol = study.get("protocolSection") or {}
    status = {key: value for key, value in (protocol.get("statusModule") or {}).items()
              if key != "expandedAccessInfo"}
    measures = ((study.get("resultsSection") or {}).get("outcomeMeasuresModule") or {}).get(
        "outcomeMeasures") or []
    return {
        "protocolSection": {
            "identificationModule": _pick(protocol.get("identificationModule") or {},
                                          ("nctId", "briefTitle", "acronym")),
            "statusModule": status,
            "sponsorCollaboratorsModule": _pick(protocol.get("sponsorCollaboratorsModule") or {},
                                                ("leadSponsor",)),
            "designModule": _pick(protocol.get("designModule") or {}, ("enrollmentInfo",)),
            "outcomesModule": {"primaryOutcomes": [
                _pick(outcome, ("measure", "timeFrame"))
                for outcome in (protocol.get("outcomesModule") or {}).get("primaryOutcomes") or []]},
        },
        "hasResults": study.get("hasResults"),
        "resultsSection": {"outcomeMeasuresModule": {"outcomeMeasures": [
            _pick(measure, ("type", "title", "timeFrame", "analyses"))
            for measure in measures if measure.get("type") == "PRIMARY"]}},
    }


def _lines(value, path: str):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _lines(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            first_measure = (index == 0 and path.endswith("outcomeMeasures")
                             and isinstance(item, dict) and "type" in item)
            yield from _lines(item, f"{path}[type={item['type']}]" if first_measure
                              else f"{path}[{index}]")
    else:
        yield f"{path}: {value if isinstance(value, str) else json.dumps(value)}"


def excerpt_text(study: dict) -> str:
    return "\n".join(_lines(excerpt(study), ""))


def title_of(study: dict) -> str:
    identification = (study.get("protocolSection") or {}).get("identificationModule") or {}
    name = identification.get("acronym") or identification.get("briefTitle") or "study"
    return f"ClinicalTrials.gov {identification.get('nctId', '')}: {name}"
