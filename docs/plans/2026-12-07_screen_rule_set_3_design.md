# Screen rule set 3: no-trade band, measured ETF cost, 2x cost line (UP-29, DX95)

2026-12-07 · research lead's goal G74 (build, not a trial) · Notion work item UP-29 · owner decision
DX95 (2026-12-07 17:00 SGT). The owner wrote "应该有一个band，band 里的都不trigger换手，或者加一个
penalization", then chose "Screen rule set 3", "25%" and "Change both".

## Why

The quick screen charged every ETF 5 bp one way and rebalanced every book to its target. G70
measured the cost per ETF: the median one-way cost is 2.2 to 4.3 bp by year, so 5 bp
overcharges most liquid ETFs. G69 failed on cost: at 5 bp IDEA-075 lost 237 bp a year. And a
fast signal paid on every small move of its target. Set 3 changes how the screen's books are
costed. Every gate of set 2 stays as it is.

## The rule

1. **No-trade band** on every book the battery costs: the signal book, the long-only book
   (long-flat or top third), each baseline book, the equal-weight long book and the DX93
   raw-Sharpe line.
   - On a rebalance day, each instrument with |target − held| > b trades to
     target − sign(target − held)·b, the band's edge. Every other instrument does not trade.
   - b_t = 0.25 / n_t, where n_t is the number of the spec's instruments with a valid
     open-to-open return that day. On a day with none, b is infinite and nothing trades.
   - The book starts flat. Every book of the spec uses the same b, so the spanning regression
     compares like with like. Turnover and cost come from the banded book.
   - Partial adjustment is not part of the rule.
   - Why the band's edge and not the target: with proportional costs, the optimal policy has a
     no-trade region. Outside it, you trade only to its boundary (Constantinides 1986;
     Davis-Norman 1990). For example, with n = 18 the band is 1.4% of the book. A holding 3
     points below a 5.6% target trades up by 1.6 points, not 3.
2. **Each ETF's measured one-way cost**, as proposed in G70's memo:
   - half its latest published 30-day median spread (G70's regression spread where none is
     published, never below one tick);
   - plus IBKR Pro tiered fees on one order of the design capital (factory config
     `capital.design`, 100,000 USD) split equally over the spec's instruments. This is G70's
     order-size rule: its `ORDER_USD` = 100,000 over IDEA-074's four ETFs = 25,000. The fees use
     the table's reference price, the ETF's 2025 mean close (G70's "the year's mean price");
   - floor: 2 bp one way. An ETF missing from the table pays 5 bp, and the report names it. A
     non-ETF (futures) spec keeps its flat cost, the report says so, and the band still applies.
3. **2x cost line.** Every set-3 report shows the net results at twice the charged cost beside
   the 1x line: the signal book, the long-only book and the joint spanning alpha t. The verdict
   reads only the 1x line.

## A target that drops to 0

Trading to the band's edge never closes a position when the target goes to 0.

- At the edge, the gap left is b, which sits inside the band. So the book keeps min(b, w − b) in
  that instrument until its target moves again.
- For example, on a 4-ETF book b = 0.0625. A target of 0.25 is first reached at 0.1875, the edge.
  When the target drops to 0, the holding trades down to 0.0625 and stays there.
- An event book (a target of 0 between events) is therefore never flat between events. Up to
  n·b = 0.25 of unit gross stays on.
- The spanning regression absorbs this static exposure: the equal-weight baseline carries the
  same band. The IC tests read the scores, not the held book, so they never see it.
- `tests/unit/test_up29_rule_set_3.py::test_a_target_that_drops_to_zero_leaves_b_held` pins it.

## Where it lives

| Piece | File |
|---|---|
| Rule fields | `alpha_research/factory/config.py` (`ScreenRules`: `no_trade_band`, `cost_model`, `cost_floor_bps`, `cost_missing_bps`, `cost_stress_multiple`; defaults are sets 1 and 2) |
| Band | `alpha_research/signals/evaluate.py` (`band_width`, `banded_held`, `portfolio_returns(..., band=)`) |
| Cost | `alpha_research/backtests/costs/screen_costs.py` and the dated table `alpha_research/backtests/costs/tables/etf_screen_costs_20261207.csv` (114 lake ETFs, 79 with a published spread) |
| Battery output (set 3 only) | `signal_eval.json`: `cost_bps_one_way` per ETF, `cost_model` (table, sha256, order size, missing ETFs, number on the floor), `no_trade_band`, `cost_stress`, `turnover.annual_turnover_banded` |
| Reports | `verdict.md` and the research pack's `report.md` (`signals/report.py: rule_set_3_cost_lines`) |
| Raw-Sharpe line | `signals/paper_table.py: screen_raw_sharpe(..., rules=)` |
| Power table | `docs/calibration/UP-29_rule_set_3_screen_power.md`, read by `lead prior` for a set-3 spec until DX165 (2026-12-21); now only a record |
| Candidate block | `docs/calibration/UP-29_candidate_rule_set_3.yaml` (the config PR enters the same values) |

## The cost table

- Built from G70's outputs: `python -m alpha_research.backtests.costs.screen_costs build
  --year-costs <etf_year_costs.csv> --published <issuer_spreads_YYYYMMDD.csv> --as-of
  YYYY-MM-DD`.
- A screen uses the latest dated file and records its name and sha256.
- Refreshed once a year from the issuers' pages: a new dated file and a data-tracker note
  (`python -m alpha_research.quant_data.tracker note costs/etf_screen_costs ...`). The old file
  stays.
- Limit: a research-pack replay of a set-3 run reads the latest table. After a refresh, an old
  set-3 pack's `research_pack check` fails until the replay is pinned to the run's recorded
  table. The failure is loud, not silent. Pinning is a follow-up for the first refresh.

What the order size does to the cost (the 2025 reference prices, before the floor):

| Spec breadth | Order (USD) | Median one-way cost | ETFs on the 2 bp floor |
|---|---|---|---|
| 4 ETFs | 25,000 | 2.22 bp | 44 of 114 |
| 18 ETFs | 5,556 | 2.41 bp | 38 of 114 |
| 104 ETFs | 962 | 5.33 bp | 0 of 114 |

On a 104-ETF spec the order is under 1,000 USD, so IBKR's per-order minimum (0.35 USD) dominates
the fee. The measured cost is then above the old flat 5 bp, which is what the rule asks for.

## What sets 1 and 2 keep

- `tests/unit/data/up29_rule_sets_1_2_golden.json` holds the battery and the DX93 line on a
  fixture, time series and cross section, under sets 1 and 2. It was generated on main at
  7b8f6bb before any set-3 code.
- `tests/unit/test_up29_rule_set_3.py` checks that the code still gives the same keys and the
  same numbers.
- None of the set-3 keys appear in a set-1 or set-2 battery.
- `precheck.py` and `audit/` are unchanged.

## The DX95 turnover table, reproduced

Annual one-way turnover of the signal book, from the saved `scores.parquet` of each recorded run
(main checkout `data/signal_runs/`). Only positions and the return-availability mask are read; no
return value is read. Script: `scripts/up29_dx95_turnover.py`. The lead's numbers started at the
target; these start flat.

| spec | scope | n | rebalance | at target | band 25% | lead's band 25% | mean gross, banded |
|---|---|---|---|---|---|---|---|
| tsmom_12_1_track_a | time series | 18 | 21 | 4.2 | 2.4 | 2.4 | 0.96 |
| dollar_trend_idea051 | time series | 6 | 21 | 4.6 | 3.4 | 3.5 | 0.73 |
| seasonality_xs_idea056 | cross section | 12 | 21 | 12.8 | 10.6 | 10.8 | 0.89 |
| vol_spike_idea052 | time series | 4 | 5 | 15.9 | 11.9 | 11.9 | 0.75 |
| rebalance_flow_6040_idea006 | time series | 2 | 1 | 31.1 | 20.0 | 20.0 | 0.75 |

**Intuition (DX85).** The band cuts turnover by 17% to 42%. The cost is exposure: a book that
starts flat and trades only to the band's edge sits b below each target. On a 2-ETF book every
holding stays 12.5 points under its 50% target, so the book carries 0.75 of its gross. The
spanning regression prices that with its beta: every book has the same band, so a smaller book
is not read as a worse one. A Sharpe ratio does not move with scale, but annual return does.

## Power and false passes

See `docs/calibration/UP-29_rule_set_3_screen_power.md` and the tracker entry for the numbers.
The IC 0 rows are the false-pass rate. The band and the cheaper cost must not let noise through.
