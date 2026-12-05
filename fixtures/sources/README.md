# Saved sources (one folder per deal)

With `LIVE_MODE=0` the agents answer every outside call from these files. With `LIVE_MODE=1`
each good live answer is written back here, so a live run also records the backup.

| File | Keyed by | Holds |
|---|---|---|
| `search.json` | search name (`official`, `m1`, ...) | search hits: `url`, `title`, `snippet` |
| `sources.json` | URL | the source: `id`, `title`, `text`, `fetched_at`, `sha256` of the content as fetched, and `record` (the full registry record) for a registry source |
| `llm.json` | call name (`extractor_a:<source id>`, `skeptic`) | the model's JSON answer |

## `deal_001/`: the demo case (EMBARK, NCT05096221)

Built from Eli's evidence in `policy/evidence/` (see `policy/demo_case.md`):
- The registry record is the ClinicalTrials.gov API snapshot taken 2026-12-05 at about 17:00 UTC.
  The agents read an excerpt of it (the fields a milestone can depend on, as the registry's
  JSON); the full record is kept for the field checks.
- The press release entry holds only the three passages Eli copied exactly on 2026-12-05, not
  the whole page.
- `llm.json` holds Gemini's answers (`gemini-3.5-flash-lite`), recorded from a live run on
  2026-12-05 over exactly these source texts.
- `search.json` was written by hand from Eli's links until a live search replaces it.

Run it: `python -m backend.agents`.
