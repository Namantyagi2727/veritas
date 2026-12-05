# Saved sources (one folder per deal)

With `LIVE_MODE=0` the agents answer every outside call from these files. With `LIVE_MODE=1`
each good live answer is written back here, so a live run also records the backup.

| File | Keyed by | Holds |
|---|---|---|
| `search.json` | search name (`registry`, `m1`, ...) | search hits: `url`, `title`, `snippet` |
| `sources.json` | URL | the page: `id`, `title`, `text`, `fetched_at` |
| `llm.json` | call name (`extractor_a:<source id>`, `skeptic`) | the model's JSON answer |

`deal_001/` is a **placeholder case with invented data** (Example Bio Inc. is not a real
company; the registry record and press release are made up). It is replaced by Eli's demo case.
