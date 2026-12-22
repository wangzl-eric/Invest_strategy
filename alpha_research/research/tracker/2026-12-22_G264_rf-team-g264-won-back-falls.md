### 2026-12-22 — G264: IDEA-091's EDA: won-back falls stay in the risk window, recommend close (researcher session bond-state)
- What: ran the EDA plan of 2026-12-13 (a month whose fall is half won back by the rebalance leaves the book's one-year
  risk window) on data to 2025-09-30, after an amendment pushed before any price was loaded (`eda_plan.md` section 9).
  Description only: no counted look, no spec, no trial, no return of the core with the rule.
- Build check: the rebuilt core gives the invested shares the plan lists for 2008 and 2020, and its allocator step agrees
  with the allocator at every rebalance.
- One fix after the first run: the core gave BIL a weight before BIL traded, so five forecast checks stopped with an
  error. The checks that had run did not use that series.
- Result: `trace_better_forecast` refuted (leaving a won-back month out forecasts better in 39% of cases against a line of
  more than half; other falls 27%) and `returns_at_stake` refuted (2.2 bp of the book a year against a line of 5), so the
  rule gives `close`. After a fall month the next quarter's volatility is 1.10 times the one-year window at the median,
  0.89 after other months. March 2020 won back 49.0% on the core, so the rule would not have touched the case that
  suggested it. Failure review and the post-hoc alternatives (volatility only) in `eda.md` section 9.
- Lead (2026-12-22): recomputed from the raw ETF files with separate code, same months and shares; the size at stake is
  3.1 bp when idle money always earns the bill rate, 2.2 bp as computed in the study. Longer histories added
  (`long_history.py`, post hoc, volatility only): SPY from 1994 and four other series give the same answer. Decision:
  close. The card goes to the graveyard with a `*role:*` line (risk warning).
- Files: `knowledge/studies/2026-12-13_eda_won_back_falls/` (falls.py, checks.py, long_history.py, eda_results.json, eda.md,
  explore_cells.py, eda.ipynb, the exploration page, build_page.py, findings.yaml, eda_plan.md section 9, study.yaml),
  `knowledge/studies/INDEX.md`, `knowledge/reports/IDEAS.md` (the card),
  `alpha_research/research/card_reasons_zh.yaml`.
- Status: COMPLETE (closed by the lead)
