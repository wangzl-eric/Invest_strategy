### 2026-12-27 — G302: IDEA-096, one of its two open definitions is settled (researcher session lead)
- The owner said on 2026-12-27, by voice, that the whole base book is to be held at 10% volatility (Notion DX203). The lead
  reads this as the answer to the first open definition: positions are scaled back up after the trend score has cut them (about
  2.5% volatility is left today). The next base book is designed that way; the record of the old one and its 1.5x limit stay.
- Still the owner's: whether the borrowing on Treasuries gets a cap of its own. The card keeps its decision of 2026-12-22
  (narrow) and its question, now with this one point. No spec, no run, no trial, no new look; no verdict or status changed.
- An earlier text of this branch said the owner had left both definitions as they were. That was wrong: it read a general batch
  approval as an answer to this question. It is gone from every file; it stays in the message of commit de91f743.
- Files: `knowledge/studies/2026-12-16_eda_modular-book/` (`eda.md`, `eda.ipynb` rebuilt, `study.yaml`, `build_page.py`, the
  page), `knowledge/studies/2026-12-16_eda_signal-decomposition/` (`study.yaml`, `page_template.html`, the page),
  `knowledge/studies/INDEX.md`, `knowledge/reports/IDEAS.md`, `alpha_research/research/card_reasons_zh.yaml`.
  Docs updated: none needed (no process change).
- Open: a second reader (E-10) for the two pages; the author cannot be that reader. The lead's boxes on them still name both
  questions as open; only the lead changes a box.
- Status: IN PROGRESS

### 2026-12-27 — G302: IDEA-017's minus sign, and equal scores in long-only screen books (researcher session lead)
- The minus sign (rank IC -0.104, t -1.60) is not a calculation error and does not mean the rule works the other way round:
  SPY beat the average of the two credit funds over the next quarter on 66.8% of the days the rule preferred shares and on
  66.7% of the days it preferred credit. It is negative because the rule preferred credit on 69% of the days. The Chinese
  texts that said "the direction is reversed" now say this.
- A booking fault was found on the way. A ranking screen's best-k book drops all names that tie at the last place. HYG and LQD
  share one score, so IDEA-017's best-one book stood empty on 155 of 258 rebalance dates. The other nine saved books of this
  kind met no such tie. The book was booked again from the saved scores with tied names sharing the place (an accounting
  correction: no run, no trial, no ledger row; the old booking first gives the saved series back exactly). In the report's
  table, above cash, 3.47% a year, volatility 6.85%, Sharpe 0.51 becomes 4.44%, 8.92%, 0.50. The recorded run, its files and the FAIL are
  unchanged; no gate reads this book.
- What it changes: in the study of 2026-12-24 the book keeps 0.6 points a year (t 0.4) after the base book, shares and
  Treasuries, not 3.3 (t 1.5), and 16 of 20 books left out (not 15) move with shares or Treasuries; in the combination study
  its row falls to Sharpe 0.67, t 2.2 and 0.9. That study now reads the repaired days itself (`optimizers.MENDED`): figure 4,
  table 4 and the comparison of 37 books were computed again (430 comparisons of optimizers with equal volatility: from 6
  better and 50 worse to 4 and 61). With the old book the same code gives the old `results.json` back in every number.
- HYG has no price before 2007-04-12, so its half of the place earned nothing until then. From that day, above cash: 6.42%,
  11.29%, 0.57 repaired, 4.83%, 8.34%, 0.58 as recorded. The repaired book first buys on 2003-10-03, the old one on 2004-02-04.
- The Chinese front of every screen no longer calls a small negative t "reversed" (IDEA-005, 008, 017, 036, 040, 048, 051 and
  055), and IDEA-017's table shows the repaired rows with their date.
- The tie counter sees only exactly equal scores. IDEA-055 has one date of 216 (2010-08-11) with all scores zero up to rounding.
- New check, part of E-17: `python -m knowledge.shared.guards ties` counts ties at the cut in the saved runs, the committed
  `tied_books.yaml` records them, and `guards check` refuses a recorded ranking screen that is missing from the record or has
  such ties and no corrected book.
- `signals/evaluate.py` is not changed: how future screens book equal scores is a definition for the owner to decide.
- Files: `knowledge/studies/2026-12-24_what_gets_in/` (`correct_017.py`, `results/`, `build_page.py`, `numbers.json`,
  `study.yaml`, the page), `knowledge/studies/2026-12-23_combination_and_optimizers/` and
  `knowledge/studies/2026-12-23_exploration_credit-funding-vs-stocks/` (`build_page.py`, the page), the IDEA-017 report and
  page, `alpha_research/research_pack/home/` (`basket_faults.yaml`, `strengths.py`, `zh_front.py`),
  eight more screen pages (IDEA-005, 008, 036, 040, 048, 051, 055, 062),
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/reports/IDEAS.md`, `knowledge/shared/guards/` (`tied_books.py`,
  `tied_books.yaml`, `stats.py`, `__main__.py`), the card audit of 2026-12-22, three test files.
  Docs updated: `docs/guides/mistake_guards.md`, `docs/guides/research_home_page.md`.
- Open: the owner's decision on equal scores; a second reader (E-10) for the pages whose words changed.
- Status: IN PROGRESS
