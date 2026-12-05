"""ClinicalTrials.gov records, read from the registry's own API as JSON.

The agents see an excerpt of the record: the fields a milestone can depend on, printed as the
registry's JSON, so a quote is a field and its value exactly as the registry reports them.
The full record is kept beside it for the code that checks fields against the term sheet.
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


def excerpt(study: dict) -> dict:
    protocol = study.get("protocolSection") or {}
    identification = protocol.get("identificationModule") or {}
    measures = ((study.get("resultsSection") or {}).get("outcomeMeasuresModule") or {}).get(
        "outcomeMeasures") or []
    return {
        "nctId": identification.get("nctId"),
        "briefTitle": identification.get("briefTitle"),
        "acronym": identification.get("acronym"),
        "leadSponsor": (protocol.get("sponsorCollaboratorsModule") or {}).get("leadSponsor"),
        "statusModule": protocol.get("statusModule"),
        "enrollmentInfo": (protocol.get("designModule") or {}).get("enrollmentInfo"),
        "primaryOutcomes": [
            {"measure": outcome.get("measure"), "timeFrame": outcome.get("timeFrame")}
            for outcome in (protocol.get("outcomesModule") or {}).get("primaryOutcomes") or []],
        "hasResults": study.get("hasResults"),
        "primaryOutcomeResults": [
            {key: measure.get(key) for key in ("type", "title", "timeFrame", "analyses")}
            for measure in measures if measure.get("type") == "PRIMARY"],
    }


def excerpt_text(study: dict) -> str:
    return json.dumps(excerpt(study), indent=1, ensure_ascii=False)


def title_of(study: dict) -> str:
    identification = (study.get("protocolSection") or {}).get("identificationModule") or {}
    name = identification.get("acronym") or identification.get("briefTitle") or "study"
    return f"ClinicalTrials.gov {identification.get('nctId', '')}: {name}"
