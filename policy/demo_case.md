# Demo case: Sarepta EMBARK (primary), Helix Bio synthetic (fallback)

Rule for all of these: we quote what the registry and the regulator say, and we label the claim against the record. We never say a company lied.

## A (chosen). Sarepta, EMBARK trial of ELEVIDYS (NCT05096221)

**Registry, verified live** from the ClinicalTrials.gov API on 2026-12-05 at about 17:00 UTC. Snapshot: `policy/evidence/NCT05096221.json`, sha256 `7370d96d…b3a0de`.
- Page: https://clinicaltrials.gov/study/NCT05096221?tab=results · API: https://clinicaltrials.gov/api/v2/studies/NCT05096221
- `overallStatus`: `COMPLETED` · `enrollmentInfo`: `{"count": 126, "type": "ACTUAL"}` · `hasResults`: `true`
- Primary outcome title, exact: "Part 1: Change From Baseline in North Star Ambulatory Assessment (NSAA) Total Score at Week 52"
- Posted analysis, exact field values: `pValue` "0.2441", `statisticalMethod` "Mixed model of repeated measures", `paramType` "Least squares mean change difference", `paramValue` "0.65", 95% CI "-0.45" to "1.74"
- Results first posted 2024-12-10, last update 2025-07-08.

**What our term sheet does with it (all code):**
- m1, enrollment complete: COMPLETED + ACTUAL → **confirmed** → $200,000 can be released after the investor approves.
- m2, primary endpoint met: results posted, primary p-value 0.2441 ≥ 0.05 → **contradicted by the record** → $300,000 stays locked.

**Press release side: READ** (in a normal browser, 2026-12-05; exact excerpt in `policy/evidence/sarepta-2023-10-30-release-excerpt.md`)
- URL: https://investorrelations.sarepta.com/news-releases/news-release-details/sarepta-therapeutics-announces-topline-results-embark-global-0 (Oct 30, 2023)
- Headline, exact: "Sarepta Therapeutics Announces Topline Results from EMBARK, a Global Pivotal Study of ELEVIDYS Gene Therapy for Duchenne Muscular Dystrophy"
- Primary-endpoint bullet, exact: "...showed an increase on the North Star Ambulatory Assessment, a measure of motor function, compared to placebo-treated patients at 52 weeks, although the primary endpoint was not met"
- Secondary bullet, exact (start): "Robust, statistically significant results on all key pre-specified secondary endpoints, including time to rise (p=0.0025), and 10-meter walk test (p=0.0048)..."
- **The release discloses the miss.** It leads with the positive findings. Don't say "the press release claimed success". The point is that a seller pitching this deal could quote the release's positive lines, and the term sheet pays on the registry field, not on wording.
- The January 2026 three-year release ("Positive Topline Three-Year EMBARK Results...") is still known **from search listings only, not read**. Don't use it on stage.

**Safe demo line:** "The release reports positive secondary results and says the primary endpoint was not met. The registry's posted primary endpoint has a p-value of 0.2441, above the 0.05 our term sheet requires. Code labels m2 contradicted by the record, and the money stays locked."

**For Naman (`fixtures/sources/`):** the registry snapshot `policy/evidence/NCT05096221.json` and the release excerpt `policy/evidence/sarepta-2023-10-30-release-excerpt.md`.

## B (not used; backup example of "unproven"). CytoDyn, leronlimab CD12 trial in severe or critical COVID-19 (NCT04347239)

**Registry, verified live** (snapshot `policy/evidence/NCT04347239.json`):
- `COMPLETED`, enrollment 484 `ACTUAL`, `hasResults` true.
- Primary outcome exact: "All-cause Mortality at Day 28". **No statistical analysis or p-value is posted** for it.

**Regulator, verified** (FDA, "Statement on Leronlimab", https://www.fda.gov/drugs/drug-safety-and-availability/statement-leronlimab, content current as of 05/17/2021). Exact fragments:
- "also failed to find any effect of the drug on the primary study endpoint"
- "with no difference seen in mortality (20.5% in the leronlimab treatment group and 21.6% in the placebo treatment group)"
- It cites "a sub-group analysis of 62 of the 394 patients studied", and says "None of these analyses met statistical significance" once corrected for multiple comparisons.

**Press release, from search results only (not read):** CytoDyn, around March 30, 2021, reported an 82% lower mortality at 14 days (p=0.0233) in the critically ill subgroup.

**Under our terms:** the registry has no p-value, so m2 is **unproven** (not contradicted). The FDA page is an official source that supports the gap. This is a good second case for "unproven", but a weaker headline, and it's about COVID, which is sensitive.

## C (fallback). Synthetic, no real company

"Helix Bio, trial NCT-DEMO-0001". A fixture registry record in the same JSON shape: COMPLETED, ACTUAL 300, results posted, primary p-value "0.31". A fixture press release headlined "Helix Bio's HB-101 succeeds in Phase 3". Same verdicts as A: m1 confirmed, m2 contradicted.

**Fully safe and fully controllable.** Say on stage that it's synthetic.

## Decision
Use **A (Sarepta)** on stage. Both the registry record and the release are quoted exactly. If the team prefers not to name a real company, switch to **C (Helix Bio)**.
