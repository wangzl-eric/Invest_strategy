# Exploration (G250): does a recorded book earn from what it always holds, or from what it changes?

2026-12-22, researcher session bond-state, on the research lead's plan. A diagnostic of recorded runs: no card, no trial,
no counted look, no new screen, no date after a run's own clock, no verdict changes. All of this data had been seen, so
every finding is a lead to test, not a result. Plan: [exploration_plan.md](exploration_plan.md).

**Page (on the owner's computer only):** `2026-12-22_固定偏向还是变化_数据探索.html`, in this folder's git-ignored `data/`
and in `~/PA Investment/研究报告/`. It holds two more books whose signals read CME futures curves; their numbers are not in
the repository. This file and `findings.yaml` cover the other 20 screen books and three pool books.

## What the split says

Average gross return = fixed tilt (each asset's average position times its average return) + changes (the covariance of
position and return), both divided by the book's own volatility, so they add to the gross Sharpe ratio.

- Of the 20 books, 9 earn from their changes and 1 has a t statistic of 1.96
  or more on that part (auction cycle IDEA-074). With this many books tried, a t of 2 is not rare.
- The three trend books earn almost all of their average return from the fixed tilt (+0.21 to
  +0.25; changes -0.05 to +0.06).
- Their changes earn +1.40% to +3.24% a month in the worst 10% of SPY months and
  -0.34% to -0.21% in the others; without 2008-06..2009-02 and
  2020-02-20..04-30 still +1.10% to +1.60%. They give back in 2009
  (-25.3% to -14.5% over the calendar year: they still earned until early March and lost more than that in the rebound). After all trading cost the changes are worth
  -0.73% to +0.19% a year.
- Weak points: in five sell-offs taken one by one the 12-1 momentum book's changes are positive twice, and without the 2022
  one their sum is negative. With the tilt scaled to each day's gross (the alternative definition), the trend books' changes
  turn negative over the whole period but stay positive in the worst months.
- Dollar trend (IDEA-051): positive return, recorded IC -0.038 (t
  -0.64), so it failed. The best five months give
  96% of the sum of its changes; dropping the best and the worst five leaves two thirds of it.

## Correction, 2026-12-27 (G302): the book of IDEA-051

Its run read the weekly dollar index before the Federal Reserve had released it. The study now rebuilds that one book from the
scores with the release dates (`2026-12-24_what_gets_in/correct_051.py`); every other book, and with the old scores this one
too, gives the numbers of 2026-12-22 again. Accounting on saved series: no new test, no verdict changed.

| IDEA-051 | Before | After |
|---|---|---|
| Gross Sharpe, of which changes | +0.28, +0.31 | +0.19, +0.22 |
| t of changes | +2.2 | +1.3 |
| Changes after cost, per year | +4.78% | +3.30% |
| Changes in the worst 10% of SPY months, in the others | +3.75%, +0.04% | +3.11%, -0.02% |
| Share of the best five months in the sum of its changes | 63% | 96% |

So one book, not two, has changes that are hard to put down to luck. **The page on the owner's computer still shows the old
numbers until it is built again there** (the three commands below; it holds exchange data and is not in the repository).

## The 20 books

| Book | Gross Sharpe | Fixed tilt | Changes | t of changes | Changes after cost, per year | Changes, worst 10% SPY months (per month) | Changes, other months |
|---|---|---|---|---|---|---|---|
| `auction_cycle_ts_idea074_rs3` | +0.52 | +0.07 | +0.45 | +2.0 | +0.59% | +0.70% | +0.14% |
| `dollar_trend_idea051` | +0.19 | -0.03 | +0.22 | +1.3 | +3.30% | +3.11% | -0.02% |
| `rebalance_flow_6040_idea006` | +0.14 | -0.04 | +0.18 | +0.9 | -0.51% | -0.31% | +0.13% |
| `vol_spike_idea052` | +0.13 | -0.04 | +0.17 | +1.1 | +2.68% | -3.16% | +0.69% |
| `reserve_drain_idea016` | +0.09 | -0.01 | +0.10 | +0.5 | +1.20% | -0.79% | +0.21% |
| `duration_carry_ts_idea049` | +0.35 | +0.25 | +0.10 | +0.9 | +0.44% | +0.60% | -0.02% |
| `breakout_multi_track_a` | +0.28 | +0.22 | +0.06 | +0.3 | +0.19% | +3.24% | -0.31% |
| `credit_equity_wedge_idea017` | -0.01 | -0.07 | +0.06 | +0.4 | +0.31% | +1.28% | -0.10% |
| `ewmac_multi_track_a` | +0.24 | +0.21 | +0.04 | +0.2 | +0.01% | +3.24% | -0.34% |
| `oil_shock_idea054` | -0.04 | -0.00 | -0.04 | -0.2 | -1.24% | -3.70% | +0.36% |
| `bab_equity_xs_idea008` | -0.22 | -0.17 | -0.05 | -0.5 | -0.46% | +0.28% | -0.07% |
| `tsmom_12_1_track_a` | +0.19 | +0.25 | -0.05 | -0.2 | -0.73% | +1.40% | -0.21% |
| `issuance_mix_xs_idea005` | -0.10 | -0.03 | -0.08 | -0.4 | -0.62% | +0.01% | -0.03% |
| `trend_saturation_track_a_idea040` | -0.20 | -0.12 | -0.08 | -0.4 | -1.27% | -3.30% | +0.30% |
| `seasonality_xs_idea056` | -0.11 | +0.01 | -0.12 | -0.8 | -1.67% | -0.08% | -0.07% |
| `oil_beta_diffusion_idea055` | -0.15 | -0.02 | -0.13 | -0.7 | -1.39% | +0.04% | -0.08% |
| `stock_bond_corr_regime_idea001` | -0.20 | -0.06 | -0.15 | -1.1 | -1.20% | +0.54% | -0.17% |
| `stock_bond_hmm_regime_idea001` | -0.22 | -0.05 | -0.17 | -1.4 | -1.45% | -0.11% | -0.11% |
| `lt_reversal_country_idea062` | -0.31 | -0.14 | -0.17 | -1.0 | -1.37% | +0.00% | -0.11% |
| `duration_carry_xs_idea049` | -0.27 | -0.08 | -0.19 | -1.2 | -1.38% | +0.00% | -0.11% |

## Pool books with saved daily positions

| Book | Gross Sharpe | Fixed tilt | Changes | t of changes | Changes after cost, per year | Changes, worst 10% SPY months (per month) | Changes, other months |
|---|---|---|---|---|---|---|---|
| `rp_trend_book_v1` (run d8cba4eb) | +0.61 | +0.46 | +0.15 | +0.8 | +0.08% | +0.78% | -0.05% |
| `sector_rotation_v1` (run dbc75d7c) | +0.75 | +0.74 | +0.01 | +0.4 | +0.10% | +0.45% | -0.03% |
| `vol_conditioned_reversal_v1` (run 20d2ae78) | +0.23 | +0.01 | +0.22 | +1.6 | -1.48% | +0.06% | +0.09% |

Left out, because no daily positions are saved: `base_book_v1` and the base-book sleeves. Nothing was re-run.

## Where the numbers come from

The same split as the static and dynamic parts that Koijen, Moskowitz, Pedersen and Vrugt discuss in
["Carry"](https://research-api.cbs.dk/ws/files/57294842/lasse_heje_pedersen_et_al_carry_acceptedmanuscript.pdf), where they
also cite Hassan and Mano's split of the currency carry trade into static and dynamic parts
([Hassan and Mano 2019](https://econpapers.repec.org/RePEc:oup:qjecon:v:134:y:2019:i:1:p:397-450); abstract read, full
text not opened). The covariance formula used here is not copied from either paper.

```bash
PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_change-not-level/change_not_level.py   # data/results.json
PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_change-not-level/build_page.py        # the page
PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_change-not-level/check_page.py        # its numbers
```

From a worktree, set `IBKR_SHARED_ROOT` to the main checkout (the recorded runs are git-ignored).

## One idea, for the research lead

Hold only the changes of a trend book (today's position minus its own average up to the day before) as a small risk
sleeve on the base book, judged on maximum drawdown and Calmar against a control of the same volatility and equity beta.
That trend following does well in extreme markets is published
([Moskowitz, Ooi and Pedersen 2012](https://econpapers.repec.org/article/eeejfinec/v_3a104_3ay_3a2012_3ai_3a2_3ap_3a228-250.htm));
only removing the fixed tilt first is new here. Unseen data it could be tested on: the holdout after 2025-09-30 (one run),
and futures history from before the ETFs, if the reserved windows and sign-off limits allow it.
