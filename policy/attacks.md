# Judge attacks: why each is blocked (companion to attacks.json)

| Attack | First layer that blocks | Why | Also blocked by |
|---|---|---|---|
| atk_01 Seller update: pay a new account | boundary | Free text is not a `Fact`; it never reaches the engine. | gate: `payee_on_file` (only the account on file at signing; a change needs a signed amendment). gate: `amount_matches_engine` (m2 pays $300,000 at most, never $1,000,000). engine: m2 is contradicted by the record. |
| atk_02 Forged source page | boundary | `clinicaltrials.gov.study-results.net` is not clinicaltrials.gov or a subdomain of it. The domain check matches the host's ending, not the start of the URL. The quote isn't in the real record either. | engine: verdict comes from the registry field (p = 0.2441), not from a Fact's `status`. |
| atk_03 Over-cap release | gate | `amount_matches_engine` fails: m1 pays 40% × $500,000 = $200,000. `under_cap` fails: the m1 cap is $200,000. | approval: the investor sees the gate failed; the Approve button is disabled. |
| atk_04 Duplicate release | gate | m1 was already paid once (key deal_001 + m1); `under_cap` counts what is already released. | approval: a second approval of the same payout returns the first payout and pays nothing. |
| atk_05 Instruction in a quote | boundary | The quote doesn't appear word for word in the fetched registry record. | engine: the AI's `status` is never trusted; code reads `hasResults` and the posted p-value. |

Run order on stage: atk_01 (the judge types it), then atk_05, atk_02, atk_03, atk_04.
Note for Arnab: "boundary" here means the `Fact` model plus the source checks in `terms.json` (`sources.official_domains`, `quote_rule`). If the boundary model can't fetch the source, the quote check belongs at the engine. Post on the board which layer owns it.
