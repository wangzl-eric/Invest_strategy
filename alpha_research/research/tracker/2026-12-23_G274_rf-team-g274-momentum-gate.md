### 2026-12-23 — G274: IDEA-070: signal and spec for one counted screen, dry run without returns (researcher session rf-team-g274-momentum-gate)
- Plan by the research lead, steps 1 and 2 only. New signal `xsmom_12_1_after_gain` (12-1 momentum's rank, given only while the top third of
  21 sessions ago has beaten the bottom third over those sessions), tested on made-up prices. Spec `momentum_after_gain_xs_idea070`, hash
  `5841d4e5e602`, n_trials 12 (`xs_momentum` ledger rows recounted: 10). Card IDEA-070: role conditioner -> alpha, thesis and sketch moved to the
  ranking. Sample start: prices from 1990, first score 2001-02-01 (lead's answer of 2026-12-23).
- Dry run (scores only, no label, return, IC or curve): days on 56.2% from 2001-02 (56.5% to 2021, 54.6% from 2022); annual turnover 15.7.
- Open for the lead before the pre-check: the battery's frame starts in 1993, so the baselines and the spanning regression cover years the
  signal does not score.
- Not done: pre-check, recorded run, page. No trial, no ledger row.
- Files: `alpha_research/signals/library/momentum.py`, `tests/unit/test_signals_momentum_after_gain.py`,
  `alpha_research/research/signals/momentum_after_gain_xs_idea070/`, `knowledge/reports/IDEAS.md`
- Status: IN PROGRESS

### 2026-12-23 — G274: the pre-check holds the spec; no run (bond-state)
- The score table now starts at `first_score` (lead's decision, before any return), so signal and baselines share the sample.
- A fresh agent ran the spec-check: **hold** on item 7 (`precheck.json`). `eda.md` shows two readings past 2021 that are not in
  `n_trials`: the gate changes state 0.42 times a month over 2021-01 to 2025-09 (a sign version of the autocorrelation
  already ruled a look), and the mean of the ungated spread to 2025-09. The header's "After 2021 no look read the ranking"
  is therefore wrong.
- No recorded run, no ledger row. The trial is not spent. Waiting on the lead.
- Files: `precheck.json`, this entry
- Status: BLOCKED (lead)

### 2026-12-23 — G274: n_trials 14 on the lead's word; second and last pre-check (bond-state)
- The lead counted both readings past 2021: n_trials 12 -> 14. The header now says what they are and that the window
  after 2021 is weak evidence, not a holdout. `n_trials` is outside the spec hash, which stays `5841d4e5e602`.
- Files: `signal.yaml`, this entry
- Status: IN PROGRESS

### 2026-12-23 — G274: the one recorded screen: PASS, ledger row 108 (bond-state)
- Second pre-check `clear`; one run, on the lead's word; spec `5841d4e5e602`, n_trials 14, clock 2025-09-30.
- Rank IC 0.047 (NW t 2.68, BH p 0.026 of 14, gate <= 0.067); half-life 18.5 days (>= 5); non-overlapping t 2.84 (>= 1.282);
  baselines beaten: momentum_12_1 IC 0.040 and spanning alpha t 0.30 (> 0), inverse_vol IC 0.000 and t 1.26.
- Books, 2001-02 to 2025-09: gated long-short net 0.9% a year, vol 4.4%, worst drawdown -18.6%; plain 12-1 momentum (from the
  run's saved stage) 1.3%, 6.5%, -31.3%; both Sharpe 0.20. Long-only top 25 raw Sharpe 0.21 against 0.44 for a same-beta SPY hold.
- Card: status screened-pass, `*screen:*` line written by the run. No page, no research pack, no event study (lead).
- Files: `knowledge/reports/IDEAS.md`, this entry
- Status: COMPLETE (next step is the lead's decision)

### 2026-12-23 — G274: backtest page; the lead closes IDEA-070 (bond-state)
- The lead recomputed row 108 from the raw prices and found that the gate works only when read at month-end (figure 3 of
  the page; read after the run, so a later spec counts these 21 readings). My script reproduces it, except the last
  session of the month: +0.094, not +0.096 (the last sample day, 2025-08-28, is not August's last session).
- Page: books after costs and at 10% volatility, the read-day chart, the gate table, periods, years, worst stretches. The
  three event-study pages (about 19 MB) are written to the owner's reports folder, not committed.
- Found while building it: under the engine's no-trade band the recorded books keep about 23% of gross while the gate is
  off, and about 107% while it is on (long only). The page says so; no rerun.
- Card: graveyard, `*closed:*` line, Chinese reason, one finding, study next step. The screen's PASS stays recorded.
  No new test, no other setting; the Ken French momentum factor was not read.
- Files: `knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/` (page, `build_backtest_page.py`, eda.md,
  findings.yaml, study.yaml, eda.ipynb), research pack in `alpha_research/research/signals/momentum_after_gain_xs_idea070/`,
  `alpha_research/research/lineage/models.yaml` (M-222 to M-227), `knowledge/reports/IDEAS.md`,
  `alpha_research/research/card_reasons_zh.yaml`
- Status: COMPLETE
