### 2026-12-27 — G302: IDEA-096 stays as it is; equal scores in long-only screen books (researcher session lead)
- IDEA-096 (modular base book) is parked, both open definitions unchanged: the 10% volatility target stays before the trend
  score (no scaling back up; about 2.5% remains) and the borrowing on Treasuries gets no cap of its own. The owner answered on
  2026-12-27 by voice with a batch approval of the lead's open questions, which takes the default written on the card's ask.
  Reason: the ladder R1 to R5 added complexity step by step and no rung beat the simpler one. It starts again when the next
  base book is built. No run, no trial, no new look; no verdict or card status changed.
- Files: `knowledge/studies/2026-12-16_eda_modular-book/` (`eda.md`, `eda.ipynb` rebuilt for the new text, `study.yaml`,
  `build_page.py`, the page), `knowledge/studies/2026-12-16_eda_signal-decomposition/` (`page_template.html`, the page),
  `knowledge/studies/INDEX.md`, `knowledge/reports/IDEAS.md`, `alpha_research/research/card_reasons_zh.yaml` (`ask` removed).
  Docs updated: none needed (no process change).
- Open: the guards check asks for a second reader (E-10) of the two pages and of the card's decision; whoever wrote the text
  cannot be that reader.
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
  its row falls to Sharpe 0.67, t 2.2 and 0.9 (a dated note; the chart and the 37-book comparison were not redone).
- New check, part of E-17: `python -m knowledge.shared.guards ties` counts ties at the cut in the saved runs, the committed
  `tied_books.yaml` records them, and `guards check` refuses a recorded ranking screen that is missing from the record or has
  such ties and no corrected book.
- `signals/evaluate.py` is not changed: how future screens book equal scores is a definition for the owner to decide.
- Files: `knowledge/studies/2026-12-24_what_gets_in/` (`correct_017.py`, `results/`, `build_page.py`, `numbers.json`,
  `study.yaml`, the page), `knowledge/studies/2026-12-23_combination_and_optimizers/` and
  `knowledge/studies/2026-12-23_exploration_credit-funding-vs-stocks/` (`build_page.py`, the page), the IDEA-017 report and
  page, `alpha_research/research_pack/home/` (`basket_faults.yaml`, `strengths.py`, `zh_front.py`),
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/reports/IDEAS.md`, `knowledge/shared/guards/` (`tied_books.py`,
  `tied_books.yaml`, `stats.py`, `__main__.py`), the card audit of 2026-12-22, two test files.
  Docs updated: `docs/guides/mistake_guards.md`, `docs/guides/research_home_page.md`.
- Open: the owner's decision on equal scores; a second reader (E-10) for the pages whose words changed.
- Status: IN PROGRESS
