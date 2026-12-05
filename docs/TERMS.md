# Demo deal: term sheet (deal_001)

**Owner: Eli.** Machine-readable copy: [`policy/terms.json`](../policy/terms.json). The code reads that file; nothing here is hard-coded. Sandbox only: no real money, no offer of securities, not legal or investment advice.

**Demo trial:** EMBARK (ClinicalTrials.gov NCT05096221), a real public registry record. The deal itself is hypothetical.

**The deal.** An investor commits **$500,000** to a biotech company in two tranches, each tied to a milestone in the company's clinical trial. A tranche is released only when the trial registry shows the milestone, and only after the investor approves.

| Milestone | Share | Amount (cap) | Proven when the official record shows |
|---|---|---|---|
| m1: Enrollment complete | 40% | $200,000 | ClinicalTrials.gov `overallStatus` is ACTIVE_NOT_RECRUITING or COMPLETED, **and** enrollment type is ACTUAL |
| m2: Primary endpoint met | 60% | $300,000 | ClinicalTrials.gov has posted results (`hasResults` = true), **and** the primary outcome's posted p-value is below 0.05 |

Deal cap: **$500,000**. Each milestone pays at most its cap, and once.

## 1. What counts as proof
- **Proof is a field, not an opinion.** "Proven" means the registry fields above pass a check in code. An AI may find and quote the record, but it never decides whether a milestone is met.
- **Only official sources:** clinicaltrials.gov (registry), fda.gov and sec.gov (regulators), over https, matched by domain. For these two milestones only the trial registry counts. An SEC filing is the company's own statement to a regulator, so it can't prove a trial result.
- **Press releases, company websites, news and blogs never count as proof,** however confident they sound. The agents may use them as leads.
- **Every quote must appear word for word in the fetched source.** We store a fingerprint (hash) of each fetched page, so the quote can be checked later.

## 2. Labels (never "false")
- **Confirmed:** the official record passes every check. Only this label can release money.
- **Unproven:** the record is missing, incomplete, out of date, or doesn't yet show the milestone.
- **Contradicted by the record:** the record shows the milestone was not met (for m2, results are posted and the primary p-value is 0.05 or higher).

We describe what the record says. We don't say anyone lied.

## 3. Payee
Money goes only to the account on file at signing (`sbx_acct_seller_001`). Changing it requires a **signed amendment** from both investor and seller, which creates a new version of the terms. A message, an "update", an invoice, a quote or an agent's output can never change the payee.

## 4. Release
Code computes the amount: share × $500,000, never more than the milestone cap. One release per milestone (the key is deal + milestone), so a retry never pays twice. The investor approves each release. Payouts go to a sandbox ledger.

## 5. When money stays locked (a person decides)
- Either side files a **dispute**.
- The record is **stale** (fetched more than 24 hours before the decision) or **changed** after the verdict.
- **Sources disagree**, e.g. a company announcement sounds positive while the registry shows the endpoint was missed. The label follows the registry, and the investor sees both.
- The **kill switch** is on.

