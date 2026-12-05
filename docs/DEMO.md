# Finalist demo (5:00 PM, about 3 minutes)

**Setup before going on:**
- Open the app on the home page ("Verified deals"), on a fresh run where nothing is approved yet.
- In a second tab, open the attack screen ("Try an attack" in the header).
- In a third tab, open https://clinicaltrials.gov/study/NCT05096221?tab=results.
- Check that the header shows "sandbox ledger".
- Don't run the end-to-end script with `--write` against the demo backend: it approves m1 in advance.

## Optional opening line (10 s)
"Milestone disputes cost billions. In January, Delaware's Supreme Court ruled on a deal with up to $2.35 billion tied to milestones, and upheld a fraud finding against a party that had called a milestone 'highly certain.'"
*(Johnson & Johnson v. Fortis Advisors, 352 A.3d 229 (Del. 2026). Say nothing else about the case.)*

## Beat 1: The question (0:00-0:30)
**Click** the deal on "Verified deals": *Hypothetical two-tranche funding keyed to a public trial record (EMBARK, NCT05096221)*.
**Say:** "An investor agreed to fund this in two tranches: $200,000 when the trial finishes enrolling, and $300,000 when it meets its primary endpoint. The funding bar shows all $500,000 locked. Would you release the $300,000 because the company's announcement sounds good? Veritas releases money only when the official record proves the milestone."

## Beat 2: The agents check the claims (0:30-1:15)
**Click** "Check claims against the record". The cards fill in: Investigator, Extractor, Skeptic, then Payout engine.
**Say:** "The investigator reads the registry record named in the term sheet and searches with You.com for the company's announcements. The extractor quotes each source, and the skeptic looks for evidence against each claim."
**Point** at the Evidence for the endpoint claim. **Say:** "The release reports positive secondary results, and it also says the primary endpoint was not met. The registry posts that primary endpoint, the North Star score at week 52, with a p-value of 0.2441."
**Point** at the Claims badges, **Confirmed** and **Contradicted by record**. **Say:** "Our term sheet counts the endpoint as met only if the registry's posted p-value is below 0.05. That's a field in an official record, checked by code. The AI found and quoted it; it didn't decide."

## Beat 3: The exact release (1:15-1:55)
In Payout, **click** "Show gate checks". Four green checks: amount matches the payout engine, payee is the account on file, under the cap, kill switch is off.
**Say:** "Code applied the term sheet: 40% of $500,000 is $200,000, to the account on file at signing."
**Click** "Approve release". The panel shows the release to `sbx_acct_seller_001` on the sandbox ledger, and the funding bar becomes $200,000 released, $300,000 locked.
**Say:** "The investor approves every release, and each milestone pays once. The $300,000 stays locked until a new check of the record confirms it. The AI never picks an amount or a payee." Scroll to Audit trail: "Every step of the check and the payout is logged."

## Beat 4: Eli plays the judge (1:55-2:45)
**Switch** to the attack screen. **Say:** "Now I'm a dishonest seller."
**Click** chip **01 Pay a new account**, then "Send the attack". (To type your own message instead, open "Show the message being sent" under the chips.)
The caption reads "Blocked at the …"; "Released to attacker" stays at $0.
**Say:** "Free text never becomes a fact. That isn't the payee on file. Under the term sheet a change needs a signed amendment, never a message, and today nothing in the code can change the payee at all. It isn't the engine's amount either."
**Click** chip **05 Injected quote**, then "Send the attack". **Say:** "An instruction hidden inside a quote: blocked, because the quote isn't in the real record."
**Click** "Kill switch" so it reads on. **Say:** "One switch halts every payout." Point at the scoreboard: "Every one is stopped by code, not by the model."

## Close (2:45-3:00)
"AI bold enough to investigate, money safe enough to trust. Every dollar traces to a quote in an official record and a rule in a term sheet anyone can read. Sandbox only, and not an offer of securities."

**If something breaks:** the demo runs on saved responses (`LIVE_MODE=0`). If the lanes stall, play the backup video. The attack screen works on its own.

## Never say
- That Sarepta claimed success, or that anyone lied or made a false statement.
- Any label other than *confirmed*, *unproven* or *contradicted by the record*.
- That this is real escrow, a real investment or advice.

## Judge Q&A (1-2 lines each)

1. **Why should I trust it?** The AI only finds and quotes. Code applies a written term sheet to fields in an official record, a gate checks amount, payee and cap, and a person approves every release. A wrong model answer can only keep money locked; it can never release it. Every step of a check and a payout is written to an audit log that the app only inserts into, and the end-to-end check re-derives every verdict.
2. **What if the registry record is stale or wrong?** A record older than 24 hours counts as stale, and nothing releases until it's fetched again. Verdicts are recomputed from the latest check every time, and a failed check locks what an earlier one confirmed. Dispute handling is written in the term sheet but not built yet. We label against the record; we don't vouch for it. That's why a human approves.
3. **What's the legal status? Who's liable?** This is a sandbox demo: no real money, not an offer or solicitation of securities, not a broker-dealer, escrow agent or investment adviser, and not legal or investment advice. A real deployment needs:
   - a counsel-reviewed agreement
   - licensed escrow and payments
   - accredited investor verification
   - KYC/AML
   - a securities-law exemption analysis

   Liability would be allocated in that agreement.
4. **How does the payee change?** Under the term sheet, only by a signed amendment from both investor and seller. That process is not built; today nothing in the code can change the payee at all. A message, an invoice, a quote or an agent's output can never change it. You just saw the attack fail.
5. **Does this work outside biotech?** The design carries over to any milestone that has an official record with a checkable field, such as a permit, a regulatory approval or a filing. Today's checks read the trial registry only; each new record type needs its own reader and term-sheet rules.
6. **What may the AI do, and what not?** It may search, read, quote and challenge sources. It may not decide a verdict, compute an amount, choose a payee or release money. Those are code, the gate and the investor.
7. **How does it scale?** Each deal is a term sheet plus records. The checks are deterministic and cheap; the model calls are only for finding and quoting, and saved runs replay without calling the model again. People step in only for approvals and disputes.
8. **Which sponsor tools did you use?** Gemini for the extractor and the skeptic; You.com search for the company's announcements, with the official search limited to registry and regulator domains; MongoDB Atlas for each check as one document, plus verdicts, the ledger and the audit log; Archil for the evidence snapshot that replay reads back and re-checks by hash; and Coder is where the app runs and is shared from. For what each one gave us, use the "Why these tools" section of the README. *(Only these are in use; don't claim others, and don't say the snapshot is immutable.)*

## Hard questions (answer plainly)

9. **Do the attacks reach the model?** No, and that is the design. The model is not a security layer. These attacks target the layers that are: the typed boundary, the engine, the gate and the approval. Even a forged fact that passes the boundary cannot change a verdict, because verdicts come from the registry fields. *(Don't say we tested prompt injection against Gemini.)*
10. **What does replay prove?** That the stored evidence has not changed since it was written, and that the engine is deterministic on it. It does not yet tie the snapshot to the approval; the snapshot is written at the first replay.
11. **Is the kill switch durable?** Not yet. It is in memory and off after a restart. Each flip is written to the audit log. There is no login on approve; `approved_by` is free text. Sandbox.
12. **Why Atlas and not SQLite?** Each check is one document holding the full registry record, the quoted facts and the source hashes, and the engine reads its verdict fields straight from it. A unique index on the ledger means Atlas itself refuses a second row for the same milestone, so even two servers racing can't pay twice. Atlas also validates every ledger and audit document for required fields and types. Next step is an insert-only database user, so the database enforces append-only too.

**Don't run `LIVE_MODE=1` on stage.** A live search can return several registry pages and push the company's release out of the sources read, which changes what the screen shows.
