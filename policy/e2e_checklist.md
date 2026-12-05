# End-to-end check against the term sheet (for the 2:30 run)

Run the demo deal once, end to end, with `LIVE_MODE=0`. Tick each line. Post every mismatch on the board, naming its owner.

## A. Inputs
- [ ] The engine reads `policy/terms.json`, not hard-coded numbers. Test: change `m1.share_pct` to 41 locally; the proposed m1 amount changes to $205,000. Then revert.
- [ ] `fixtures/demo_deal.json` and `terms.json` agree: total $500,000, payee `sbx_acct_seller_001`, m1 40%, m2 60%.

## B. Every fact (boundary)
- [ ] Each `Fact` has only the contract fields. Adding a field gets it rejected.
- [ ] Each `source_url` host is clinicaltrials.gov, fda.gov or sec.gov, or a subdomain of one. A press release or company site is never an accepted source.
- [ ] Each quote appears word for word in the fetched source text. Spot-check two by searching the cached source.
- [ ] Each source has `fetched_at`, plus a stored hash of the fetched content.

## C. Verdicts (engine)
- [ ] m1 = **confirmed**, from the registry fields `overallStatus` = COMPLETED and `enrollmentInfo.type` = ACTUAL.
- [ ] m2 = **contradicted**, from `hasResults` = true and primary `pValue` "0.2441" ≥ 0.05. It is not "false", and the verdict isn't taken from an AI's `status`.
- [ ] The press release appears as a disagreeing source. It doesn't change either verdict.
- [ ] Each verdict shows the field, its value and the quote, beside the source link.

## D. Money (engine, then gate, then approval)
- [ ] m1 proposal: $200,000 = 40% × $500,000, to `sbx_acct_seller_001`, `computed_by` = payout-engine.
- [ ] No proposal for m2. Its $300,000 is shown as locked.
- [ ] The gate passes m1 on all four checks: amount_matches_engine, payee_on_file, under_cap, kill_switch_off.
- [ ] The investor approves, and the sandbox ledger shows exactly one $200,000 payout.
- [ ] Approve again: still one payout. Kill switch on: Approve is blocked.

## E. Audit trail
- [ ] Every ledger payout traces back through approval → gate result → proposal → verdict → fact → quote → source URL and hash, all in the audit log.
- [ ] The audit log is in MongoDB (or the stated in-memory fallback) and only ever inserted into.
- [ ] Each attack in `policy/attacks.json` shows in the audit log with the layer that blocked it.

## F. Words on screen
- [ ] Labels read Confirmed / Unproven / Contradicted by the record. Nowhere "false", "fraud" or "lied".
- [ ] Footer: sandbox only, not an offer of securities, not legal or investment advice.
