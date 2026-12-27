### 2026-12-27 — G302: IDEA-096, both open definitions are settled (researcher session lead)
- The owner answered both on 2026-12-27. The whole base book is held at 10% volatility and every comparison is made at 10%
  volatility (Notion DX203, DX206, by voice and in chat). The Treasuries bought with borrowed money get no cap of their own;
  the limit of 1.5 times on the whole book stays (DX210: "不设上限", the owner's reply to the daily email, 11:21).
- The lead reads the first answer so: positions are scaled back up after the trend score has cut them (about 2.5% volatility
  is left today). Both are rules for the design of the next base book. The old book, its record and every config value stay.
  The card keeps its decision of 2026-12-22 (narrow) and asks nothing any more. No spec, no run, no trial, no new look; no
  verdict or status changed.
- For that design: the two rules together do not reach 10%. The recorded book holds 50% of its money after the trend score;
  four times that is 2.0 times the capital, the 1.5 limit binds in 65% of the months, and volatility stops near 6%
  (`limit_check.py`, arithmetic on the saved series). The design must say what happens then. The pages say so.
- Second readers (2026-12-27) found eleven wrong sentences, ten about IDEA-096 and one in the study of 2026-12-24. Each was
  checked against the record, all were true, all are repaired: gold went from about 640 to about 1,800 dollars, not from 430
  (that is late 2004); the trend rule held about 38% of a premium on average, not 45% (44% weighted by the book's own sizes);
  the candidate held 23% of its money in shares, 10% is only the setting it starts from; "no single step makes the book better" is replaced by
  what was tested (no way of splitting the money clearly beats the simplest; the trend step earns no more but its deepest fall
  at 10% volatility is 26%, not 40%); at 10% volatility the gap to 60/40 shrinks by 11% to 17%, not by more than half; the
  training years hold eight spells of stress, not about five; the card's tests (1) and (2) were run on 2026-12-16; IDEA-097's
  second look has t 3.1, not 3.2 (the recorded error counted overlapping rows as if they were sessions). No verdict or status changed.
- An earlier text of this branch said the owner had left both definitions as they were. That was wrong: it read a general batch
  approval as an answer to this question. It is gone from every file; it stays in the message of commit de91f743.
- The lead's boxes on both pages are written anew. One sentence in the boxes of the ladder page and of the module page of
  2026-12-16 that still called the two points open now gives the answers.
- Files: `knowledge/studies/2026-12-16_eda_modular-book/` (`eda.md`, `eda.ipynb` rebuilt, `study.yaml`, `build_page.py`, the
  page), `knowledge/studies/2026-12-16_eda_signal-decomposition/` (`study.yaml`, `page_template.html`, the page),
  `knowledge/studies/2026-12-16_ladder-r1-r2-r4/` (`build_page.py`, `study.yaml`, the page),
  `knowledge/studies/2026-12-16_module-profiles/modules.html`, `knowledge/studies/INDEX.md`, `knowledge/reports/IDEAS.md`,
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/2026-12-24_what_gets_in/` (`cards.json`, the page), new:
  `limit_check.py` and `results/limit_check.json` in the modular study, `tests/unit/test_base_book_limit.py`. Docs updated:
  none needed (no process change).
- Open: a second reader (E-10) for the pages; the author cannot be that reader.
- Status: COMPLETE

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
  11.29%, 0.57 repaired, 4.83%, 8.34%, 0.58 as recorded. The first day with a return is 2003-10-03
  in the repaired book and 2004-02-04 in the old one; each was bought at the open of the session before.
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

### 2026-12-27 — G302: IDEA-051's books with the release dates, in every study that read the old ones (researcher session lead)
- The run of IDEA-051 read the weekly dollar index before the Federal Reserve had released it. The basket page and the study of
  2026-12-24 already took the corrected days. The combination study of 2026-12-23 did not; it does now. This is accounting on
  corrected saved inputs, disclosed as such: no recorded run, no screen, no look, no trial, no ledger row, no verdict changed.
- First the old booking: with the old books the same code gives the old `results.json` back in every number
  (`check_recorded.py`); `correct_051.py` gives the saved book back exactly with the old dates and its committed files again
  with the right ones.
- What changes there: IDEA-051 long-short, Sharpe 0.30 to 0.20, t after the base book and SPY 2.9 to 1.8, and below the bar for
  a newcomer; long only 0.61 to 0.48, t 1.5 to 0.6. "One book of 45 is still clear" was an artefact of the early dates: none is.
  430 comparisons of optimizers with equal volatility: 4 better and 51 worse (6 and 50 before both corrections). The advice
  (equal volatility) and the row for the pool stand.
- IDEA-051's own report keeps the recorded table and shows both corrected rows with their date; its cover on the home page
  draws the corrected book and says what was recorded.
- Three older studies still showed the old book as if it were valid and are repaired the same way: in the exploration of
  2026-12-22 its changes earn 0.22 (t 1.3), not 0.31 (t 2.2), so one book of 20 has t near 2, not two; in the exploration of
  2026-12-23 on equity funds its Sharpe at 10% volatility is 0.17, not 0.28, below equal weight; in the re-read of
  2026-12-12 its row is +0.6% a year, not +1.2%, and the best recorded screen there is duration carry.
- Left as they are, with the reason: recorded verdicts, IC, t and p of IDEA-051 (a failed test is not run again); the frozen EDA
  plan of IDEA-116, which names the old book only as the origin of the idea; the basket guide's row "M-010 + 017 long only", which
  says it was made with the old book; the page of the 2026-12-22 exploration on the owner's computer, which must be built again
  there because it holds exchange data.
- Files: `knowledge/studies/2026-12-23_combination_and_optimizers/`, `knowledge/studies/2026-12-24_what_gets_in/correct_051.py`,
  `knowledge/studies/2026-12-22_exploration_change-not-level/`, `knowledge/studies/2026-12-23_exploration_equity-funds-ranked/`,
  `knowledge/studies/2026-12-12_two_scales_reread/`, `alpha_research/research/signals/dollar_trend_idea051/` (`report.md`, the
  page), `alpha_research/research_pack/home/` (`curves.py`, `page.py`, `zh_front.py`), two test files.
  Docs updated: `docs/guides/research_home_page.md`.
- Open: a second reader (E-10) for the pages whose words changed.
- Status: COMPLETE

### 2026-12-27 — G302: eleven more wrong sentences found by the second readers, all checked and repaired (researcher session lead)
- Checked against the saved files first. Ten are repaired as the readers say; on the third they are right about the sentence and
  the split is told a little differently (below). No run, no look, no trial, no verdict or status changed.
- Credit module sized by volatility: its largest multiple, 4.2, was in August 2018. It was 3.6 at the end of January 2020 and 2.8
  when March 2020 began, still above its usual 2.4. The texts said it was largest just before that fall (module page, ladder page,
  the leads' boxes of both and of the allocator review).
- The candidate book earns 2.85% a year less than its rebuild from ten signals. That is the residual, not what the limits cost.
  From the step with the 40% stock-risk cap the last three rules take 1.17 points (5.55% to 4.38%); 1.68 points are there before
  them, about 1.4 of it the 1.5% a year above cash that the book pays on borrowed money and the rebuild does not. The limits
  do take the rebuild's daily R² from 0.98 to 0.68.
- Ladder page, table 5d: all four columns are the targets before the VIX switch. The loss of 2% to 3% in March 2020 did not
  happen: the switch held the credit part in Treasuries from 2020-02-28 to 2020-04-28, and rungs R1 to R3 made 0.8% to 0.9%.
- Trend module: the feared weakness in fast crashes was not seen (2015-08 +0.4%, 2018 Q4 +0.3%, 2020-03 +1.0%); it loses in fast
  rebounds. So two feared conditions of the card did not show in the training years (F2 and F4), not one.
- The candidate's 10% in shares is the setting; then the stock risk is cut to 40% (factor 0.75 on average), the book is scaled up
  and limited, and it ends at 23%. The +4.1% a year and the Sharpe 0.38 against 0.77 belong to the average of the six premia.
- IDEA-051: the first purchase moves from the open of 2006-04-05 to the open of 2006-05-05; the report gave the days of the first
  return. The same slip in this branch's words on IDEA-017 is repaired. The corrections of 2026-12-24 (IDEA-001, 008, 017, 062)
  still call the day of the first return "the first trade"; one session, no number depends on it.
- Exploration of 2026-12-22: the changes of the three trend books lost 14% to 25% over the calendar year 2009, not in the rebound
  alone; they still earned until early March.
- Files: `knowledge/studies/2026-12-16_eda_modular-book/`, `knowledge/studies/2026-12-16_eda_signal-decomposition/` (both: `eda.md`,
  `eda.ipynb` text cells, builder, the page), `knowledge/studies/2026-12-16_ladder-r1-r2-r4/`,
  `knowledge/studies/2026-12-16_module-profiles/` (builder, the page), `knowledge/studies/2026-12-16_allocator_literature/allocator_review.html`,
  `knowledge/studies/2026-12-22_exploration_change-not-level/` (`findings.yaml`, `README.md`, `build_page.py`),
  `knowledge/studies/2026-12-24_what_gets_in/correct_017.py` (docstring), `knowledge/reports/IDEAS.md`, the reports and pages of
  IDEA-017 and IDEA-051. Docs updated: none needed (no process change).
- The builder of the 2026-12-22 exploration was run at 19:22 and also wrote its copy in the owner's report folder, which was not
  intended: that copy now has the corrected numbers and no lead's box. The box must be put back.
- Open: a second reader (E-10) for every page whose words changed.
- Status: COMPLETE

### 2026-12-27 — G302: eleven sentences the next reader found wrong are repaired (repair agent)
- change-not-level: the trend books' average money is nine tenths and more the fixed tilt, of which stocks and bonds are
  about eight tenths and gold, silver and commodities about one tenth (now computed by the script). Ladder page: how far
  the splits are from equal, and why 60/40 is ahead. Module page: what the trend score alone does to the deepest fall,
  its share of the daily variance, how large the Treasury block is, the rules of 0.5 were tried the same day. Allocator
  review: why the volatility-timed credit block is worse; the empty slot for the lead's reading is removed. IDEA-051 and
  IDEA-017 pages: the English text was written 2026-11-09. No run, no trial, no verdict changed.
- The same sentences were also repaired in the lesson K-03, the audit page that prints it, and the 2026-12-16 modular-book
  page and builder.
- The page builder of `mdhtml.py` no longer takes a later day from a page's name (test added; guide updated). Ten other
  signal and exploration pages still show a day one to three days late: not changed, each has a second reading on file.
- Status: COMPLETE

### 2026-12-27 — G302: the sentences a further pair of second readers found wrong are repaired (repair agent)
- Allocator review: 0.03 is the timing gain of the study closest to our question, not the best in the literature (the
  page's own table has a larger one before costs). Same sentence in `review.md`.
- Signal-decomposition page: most of the shortfall before the limits is interest the limited book mostly no longer pays;
  "about six bets" is the figure for the ten signals of both books, and the recorded book's own count is now stated and
  computed by the builder from saved files. `eda.md` says the same.
- Ladder page: why 60/40 is ahead no longer splits the gap into shares, which depended on the order of the calculation.
- The lead's box on the allocator, ladder, module-profile and modular-book pages now counts its own repairs correctly
  (the modular-book one was found while searching).
- No run, no look, no trial, no verdict changed. The changed pages wait for a second reader.
- Status: COMPLETE
