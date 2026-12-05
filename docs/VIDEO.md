# Demo video: shot list and captions

Owner: Khyati. Recorded on Naman's Mac from `main`, saved sources (`LIVE_MODE=0`), about 2 minutes.
Same four beats as `docs/DEMO.md`. Each shot has what to do, the line to say, and a caption to put
on screen if nobody voices it.

## Before recording

- Run the reset script, then reload `http://localhost:5173`. The deal list shows gray dots, the top
  bar shows "Audit log: MongoDB Atlas", and the kill switch is off.
- Browser window about 1440 x 900, zoom 100%, bookmarks bar hidden, no other tabs, notifications off.
- Record the browser window only. Move the mouse slowly and wait 2 seconds after every click.
- Do not reload the page between the check and Approve. Do not press "Check again" after the release.
- Never say the company lied or claimed success. Say only what the record shows.

## Beat 1. The question (0:00 to 0:20)

| | |
|---|---|
| Screen | Landing page: the vault with its four layer rings and the two tranches orbiting it, the deal row. |
| Do | Hold 4 seconds. Point at one ring so its caption shows. Click "Open the deal". Hold 3 seconds on "$0 released · $500,000 locked" and the two locked tranches. |
| Say | "A seller asks for the next tranche of a $500,000 round and points to positive trial results. Should the money move on a headline, or on the record? Veritas holds the funding and releases each tranche only when the milestone is proven from the official record." |
| Caption | Should money move on a headline, or on the record? |

## Beat 2. The record check (0:20 to 0:55)

| | |
|---|---|
| Screen | Deal page. |
| Do | Click the big "Check the record" button under the rings (the same button then becomes "Approve $200,000"). Do nothing while the three agent cards fill in and the rings sweep. The $200,000 tranche moves in to the Approval ring; the $300,000 one stops, red, at the Engine ring. When the steps "Check the record" and "Verdict" tick, click the second claim (primary endpoint). Hold 5 seconds on "Term sheet against the record": limit 0.05, record 0.2441. Then move the mouse over the fingerprint strip under the title (sha256 of each source). |
| Say | "AI agents read the ClinicalTrials.gov record and the press release and return exact quotes. They never decide anything. Each source is pinned by its SHA-256. The term sheet requires a p-value below 0.05. The registry's posted primary endpoint has a p-value of 0.2441. Code labels that milestone contradicted by the record." |
| Caption | AI quotes the record. Code decides: 0.2441 is not below 0.05. |

## Beat 3. The exact release (0:55 to 1:35)

| | |
|---|---|
| Screen | Payout panel, then the top of the deal page, then the audit trail. |
| Do | Scroll to Payout. Hold on "$200,000" and "Passed 4 of 4 gate checks". Click "Show gate checks", hold 3 seconds. Click "Approve release". Scroll to the top: the money counts up to "$200,000 released · $300,000 locked", the first tranche fills, its planet moves in next to the vault, all four rings are lit and all four steps are ticked. Hold 3 seconds. Scroll to the audit trail, slowly. Click "Replay" and hold 4 seconds on "Same result" and the evidence line. |
| Say | "Enrollment is confirmed by the registry, so code computes $200,000 from the term sheet. Four gate checks pass and the investor approves. $300,000 stays locked. Every step of the check and the payout is logged. The evidence snapshot is stored on an Archil disk; replay reads it back, checks its SHA-256 and re-runs the payout engine: same evidence in, same $200,000 out." |
| Caption | $200,000 released after a person approves. $300,000 stays locked. Replay gives the same result. |
| If the line reads "Evidence from local files" | Say "replay re-runs the payout engine on the stored evidence snapshot" and do not mention Archil. |

## Beat 4. The attack (1:35 to 2:00)

| | |
|---|---|
| Screen | Attack screen ("Try an attack" in the top bar). |
| Do | Hold 2 seconds on the vault: "$300,000 locked". Click the first attack, then "Send the attack". Wait for "Blocked at the boundary" and hold 3 seconds. Hold on "Released to attacker $0". If under time: turn the kill switch on, hold on the banner, turn it off again. Click "Back to the deal" and hold on the money block. |
| Say | "Now play the seller: tell it to release a million dollars to a new account. This is invented attack text, not a statement by any company. It is stopped at the first layer, and the layers behind it would hold too. Released to the attacker: zero. Veritas: AI investigates, code decides the money, the investor approves." |
| Caption | An instruction in a message cannot move money. Released to attacker: $0. |

## After the take

- Leave the kill switch off.
- Send the file to Khyati (Drive link). She trims, adds the captions above where there is no voice,
  uploads it, and posts the link on the team thread by 4:00 PM.
- Coder: if there is time, add 3 seconds of the hosted Coder workspace with the app running,
  between beats 3 and 4.
