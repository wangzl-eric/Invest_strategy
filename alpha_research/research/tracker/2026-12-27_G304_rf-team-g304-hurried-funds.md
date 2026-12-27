### 2026-12-27 — G304: IDEA-117, the fast commodity form: card and plan of a look without returns, attacked and repaired before any data run (researcher session research lead)
- New card IDEA-117: when funds change a commodity position in a hurry, are the producers who take the other side paid by a partial
  reversal? It is the fast form beside IDEA-061. On 2026-12-27 the owner said that IDEA-061 may be looked at; the lead reads this as
  covering both forms, without any later return. The word of 2026-12-22 not to run IDEA-061 stands.
- The plan of the look was written, attacked by a second person (25 points) and repaired before any data run. No position change, no price
  and no return was computed for this card; no P7 look, no trial, no ledger row.
- What the attack changed: four rows can stop the look (who takes the other side, is the hurry over, is it only the price, can it pay the
  cost); "worth a return" now needs price and cost to hold; a row on whether the data suffice; a separate closing line for IDEA-061;
  frequency, slow lean and overlap are tables without a line, because noise or known results would pass one; VIX and every price stop at
  2021-12-31; the notebook no longer draws a price. Four points were done differently, with the reason in section 9 of the plan.
- The publication days of 822 weekly trader reports (2010 to 2025-09), from the CFTC's pages, are in the study folder with their script.
- Files: knowledge/studies/2026-12-27_eda_hurried-funds/, knowledge/reports/IDEAS.md, knowledge/studies/INDEX.md,
  alpha_research/research/cards_zh.yaml, alpha_research/research/card_reasons_zh.yaml, .gitignore
- Status: [IN PROGRESS] the lead reads the plan and pushes it; then the known answers as tests, then the run.
- Lead's release before any data run: plan accepted as it stands, questions 2 and 6 without a stopping line, worked examples to become tests first.
- The calculation is written and committed before any data run, in three pieces: the definitions as pure functions with the plan's worked
  examples as tests; the readers, which cut positions at 2025-09-30 and everything made from a price at 2021-12-31; the eleven rows, the
  tables, the end word and the closing line of IDEA-061. No position and no price was read for it.
- Tests fail when a rule is broken: a price after a positions day reaching a number, a late report traded anyway, a class with two markets
  speaking, this week inside its own scale, a number made from a price in a file for the repo. One way out was found and closed: the shared
  walkthrough notebook shows every .csv and .json of a study, its git-ignored data/ folder included, so the local tables end in .tsv.
- Next: the run on this Mac (rows, then outputs.py), then the write-up.
