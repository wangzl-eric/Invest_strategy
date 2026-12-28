### 2026-12-28 — G317: a market state read at every close, card IDEA-120 and its plan (base-book researcher)
- New card IDEA-120: a fast and a slow trend of shares and of Treasuries, read at every New York close, first from SPY and IEF alone, then averaged with HYG, GSG and GLD. Each leg of 60/40 is cut by half per bad reading, the money sits in bills. It deepens IDEA-086, under a written exception for this one design; that card's recorded FAIL stays.
- The plan (`eda_plan.md`) fixes the state, the book, the 37 falls, the lines and three looks before any data run. First piece without returns: two programs and one table (how often the switches turn, how often steps 2 and 3 differ, trades a year). The looks wait for a written release.
- Part 2 and 3 done the same day: both programs agree (switches, trades, daily returns within 1e-14, compared by differences only). No switch turns bad more than 1.23 times a year (line: 2). The many-asset step has 19.4% of the money out on average, own trend 13.2%, so by the plan's own rule it can no longer replace own trend. No return has been looked at.
- Found on the way: `get_trading_days` in `alpha_research/backtests/calendar.py` silently returns only the last twenty years. Only tests use it; not changed here.
- Written before the release (lead's word, 2026-12-28): the programs for lines 3 to 7, the table of falls and the reading of IDEA-086's saved book, twice (`looks.py` + `saved_gate.py`, `second_looks.py`), with `look_rules.md` for what the plan leaves open. Tested on hand-worked cases and on made-up prices only, where both agree on every number. They refuse to run without the released commit. No real return was opened.
- Files: `knowledge/studies/2026-12-28_eda_market-state/`, `tests/unit/test_eda_idea120.py`, `tests/unit/test_eda_idea120_looks.py`, `knowledge/reports/IDEAS.md` (card, one line on IDEA-086, five return links), `cards_zh.yaml`, `card_reasons_zh.yaml`, `knowledge/studies/INDEX.md`
- Status: IN PROGRESS

### 2026-12-28 — G317: looks 1 and 2 of IDEA-120 run once, look 1 is a no (RF-TEAM base-book)
- Released by the lead in writing on `f5ec2769` (2026-12-28 18:36). Two programs agree on every number; ledger rows 114 (P7-1) and 115 (P7-2). IDEA-086's saved days were given back to 1e-10.
- Look 1 passes lines 3, 4, 5 and 7 and misses line 6: without the fall that begins on 2008-08-28 its Sharpe ratio above cash is 0.855 against 0.870 for the noise-matched mix. The implication on pressure is refuted (median 4 sessions, line 5). Step 3 misses line 6 too and is out more: a hint only.
- Failure review in `eda.md` section 9, numbers from `review_numbers.py`: 63.9 of the 81.3 points avoided come from 11 falls in which the shares were already cut; 76.5 of the 94.8 points given up lie in the 21 sessions after a low; one of 12 cuts of shares paid.
- **Mistake found after recording:** both rows carry the family `macro_regime`, the card says `ts_momentum` (hard-coded in `looks.py`; neither program checks it). No line depends on it. The ledger was not changed; the lead decides.
- Files: `eda.md`, `looks.json`, `p7_looks.json`, `review_numbers.py`, `review.json`, `checks.py`, `eda_results.json`, `study.yaml`, `IDEAS.md` (this card), `card_reasons_zh.yaml`
- Status: COMPLETE for looks 1 and 2; the card's close is the lead's decision

### 2026-12-28 — G317: IDEA-120 closed, and a check of the family of a look (RF-TEAM base-book)
- The lead recomputed both looks and the failure review with a program of their own, from the plan's text only, and got the same numbers; the card is closed on line 6. Not covered by that recomputation: the median of 4 sessions (both programs of the study give it) and the dates in the table of falls. For IDEA-086's saved line their fixed mix is rebalanced a little differently, so the text says "about the same", "about four tenths" and "about seven tenths" only.
- Look 3 was not released: the returns of 1994 to 2006 stay unread on this card.
- **Family recorded wrong:** ledger rows 114 and 115 say `macro_regime`, the card says `ts_momentum`. The rows stay. Adjusted p-values 0.43 and 0.37 in the recorded family (11 and 12 specs), 0.29 and 0.28 in the right one (22 specs); no verdict changes. **A later test in the `ts_momentum` family counts these two looks in its own `n_trials`.**
- So that it cannot come back: `python -m knowledge.shared.eda check` holds a look recorded under another family than its card's (`predictive.wrong_family`). The two rows are the only known exception, with the reason; three failing cases in `tests/unit/test_eda_toolkit.py`. No other look in the ledger has this fault.
- The page opens in Chinese (`eda_zh.md`) with two charts (`draw.py`, numbers of `review.json`): what each fall avoided and gave back, and the twelve cuts of shares.
- A second reader read the page three times; their points on size above the 1.5 limit, on what is built into the points given back, and on the worst month are now said on the page.
- Files: `knowledge/shared/eda/{predictive,gate}.py`, `tests/unit/test_eda_toolkit.py`, `docs/plans/2026-11-19_eda_step_design.md`, the study folder, `IDEAS.md`, `card_reasons_zh.yaml`
- Status: COMPLETE
- The lead recomputed the page's new figures with their own program (falls, the 21 sessions after lows, worst months, days above
  1.5 times, betas): all agree. The betas on the page are daily (0.31 and 0.63 for the trend switch); by month, as in the site's
  other tables, the switch has 0.44 and 0.90, against 0.45 and 0.92 for 60/40 held. The page now says "that day", the lead's box
  says it in words
