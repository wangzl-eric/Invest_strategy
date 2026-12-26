# EDA — IDEA-064 Equity baskets near their 52-week high keep rising

*2026-12-02 (researcher etf-theme-xs, plan goal G3) · descriptive data to 2025-09-30, P7 looks to
2021-12-31 (lake only; ETF bars of the theme pool's 77 equity picks, 2000-01 →, 309 month-ends;
regime states from `regimes.py`) · plan: [eda_plan.md](eda_plan.md), committed and pushed before
any data run; its amendment of 2026-12-02 (split-adjusted price) committed before the rerun and
before either P7 look · notebook: [eda.ipynb](eda.ipynb) · two counted P7 looks (ledger rows 28
and 29).*

> **Corrected 2026-12-24:** the error of the recorded t counted the overlapping rows as if they were sessions (G238). At the right lag P7-1 reads t 1.17 and p 0.122 (recorded 1.23 and 0.109). The recorded tables keep the values as first read.

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-064, reason in force: nearness to the 52-week high adds nothing beyond 12-1 momentum (rank IC +0.0041, the interval holds zero).

**In one line.** The 52-week high is a real trading point for these ETFs: dollar volume jumps 15%
on a fresh high ($t$ 10.5) and is 4% higher just below the high than further down ($t$ 10.0).
Nearness ranked next month's returns in the training period (rank IC +0.023, $t$ 1.2, inside the
written prior). But almost all of that is 12-1 momentum: the part of the rank that momentum does
not explain has a rank IC of +0.004 ($t$ 0.2). Across ETFs, nearness is half a momentum sort and
half a low-volatility sort. A screen must beat the 12-1 momentum baseline, and at an increment of
0.004 its power is 0.06. **Recommendation: stop the card, no spec.**

## 1. Economic logic

The card's chain: holders anchored to the 52-week high sell into it to lock in a gain and will not
sell far below it (disposition). Their trading meets the news at the reference point, so prices
under-react, and the basket near its high keeps beating the basket far below its high.

What the data showed, link by link:

- **Who (trading at the reference point): holds.** On the day an ETF sets a fresh 52-week high
  (its first in 21 sessions), its dollar volume is 15% (0.140 log points) above its own 63-session norm, beyond what
  the size of that day's move explains ($t$ 10.5, 2,286 fresh highs, 2002–2025-09). The next day
  it is 19% above. A fresh low draws more: +18% on the day and +26% the next. Trading clusters at both
  ends of the 52-week range. That fits holders who use the range as a reference point, but it fits
  an attention story just as well (a new high or low is news in itself). So this row shows *that*
  the high is a trading point. It does not show that the trading misprices.
- **Pressure (selling just below the high): holds.** On ordinary days (no fresh crossing), turnover
  in the top band (nearness 0.98–1) is 4.2% above the 0.90–0.98 band ($t$ 10.0). It is 6.6% below
  that band at 0.80–0.90 ($t$ −15.4), and 16% below it under 0.80 ($t$ −26.3). Volume falls
  steadily the further a fund sits under its high. That is the disposition pattern: losers are
  held, and the shares near the high trade.
- **Trace (a trait of its own): undecided.** Month by month, the nearness rank correlates 0.49 with
  the 12-1 momentum rank and 0.53 with the inverse-volatility rank (−0.27 with beta). Together the
  three explain 60% of the rank (residual share 0.40). The overlap with momentum is lower than the
  plan feared (it expected 0.5–0.75), but the overlap with low volatility is higher than it allowed
  (under 0.4 expected; 0.6 would have refuted it). A low-volatility fund has shallow drawdowns, so
  it sits near its high most of the time. The rank is persistent enough for a monthly rebalance
  (1-month rank autocorrelation 0.75; 70% of the top third still there a month later; a name stays
  in the top third 3.2 months on average). It also separates the names (median interquartile range
  of nearness 8.0 pp).
- **Returns: positive, but it is momentum.** P7-1: the month-end nearness rank against the next 21
  sessions' total return, 2001–2021, gives a mean rank IC of **+0.0228** ($t$ 1.17, one-sided $p$
  0.12, at the right lag; recorded 1.23 and 0.11; 252 month-ends). That is inside the written prior (0.015–0.025). P7-2: the part of the
  nearness rank that the 12-1 momentum rank does not explain gives **+0.0041** ($t$ 0.24, $p$ 0.41),
  under a fifth of P7-1.

**Reading.** Anchoring leaves its trace in volume, as the literature on stocks reports. In these
baskets, though, the price signal it should produce is not separate from the momentum the screen
already holds as a baseline. George & Hwang found that among stocks nearness subsumes momentum.
Among sector, theme and country ETFs, momentum subsumes nearness. By the plan's fixed reading:

- the mechanism is **unclear**: who holds, but `nearness_is_its_own_trait` is undecided, so it is
  neither supported nor refuted;
- the card is **not settled by the plan's rule**: P7-2 is above zero, and the correlation with
  12-1 is 0.49, below 0.85.

The recommendation to stop rests on power (section 6).

## 2. Implications: results

> Which day: `high_vol`, `low_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `volume_jumps_at_the_high` | who | Holders act at the reference point: trading jumps on the day a basket sets a fresh 52-week high or low, more than its price move alone explains | fresh-high coefficient <= 0, or t < 1, after the |r| control | holds — +0.140 log dollar volume on a fresh high (t 10.5), low +0.169 | n_obs 388764, n_fresh_high 2286, n_fresh_low 1109, b_fh0 0.14, t_fh0 10.5, b_fh1 0.177, t_fh1 13, b_fl0 0.169, t_fl0 6.77, b_fl1 0.234, t_fl1 9.14 |
| `turnover_high_just_below_the_high` | pressure | Disposition sellers meet buyers just below the high, so turnover is higher there than in the middle of the range | the [0.98, 1) band not above the base [0.90, 0.98) (<= 0) | holds — +0.041 log volume just below the high (t 10.0) | n_obs 351116, b_098_100 0.0414, t_098_100 10, share_098_100 0.184, b_080_090 -0.0687, t_080_090 -15.4, share_080_090 0.22, b_below_080 -0.174, t_below_080 -26.3, share_below_080 0.205 |
| `nearness_is_its_own_trait` | trace | The nearness rank is not 12-1 momentum relabelled and not a volatility or beta sort | mean correlation with 12-1 momentum >= 0.85, or with inverse volatility >= 0.6 | undecided — rank corr with 12-1 0.49, inverse vol 0.53, beta -0.27 | rho_mom_12_1 0.494, rho_mom_12_1_p10 -0.029, rho_mom_12_1_p90 0.88, rho_inv_vol 0.534, rho_inv_vol_p10 0.279, rho_inv_vol_p90 0.745, rho_beta -0.274, rho_beta_p10 -0.573, rho_beta_p90 0.0543, residual_share 0.402, n_month_ends 297 |
| `rank_persists_past_the_hold` | trace | The rank is slow enough for a monthly rebalance and the 30-day hold | 1-month autocorrelation below 0.4, or under half of the top third still in it a month later | undecided — 1-month rank autocorrelation 0.75, 70% of the top third kept | ac_1m 0.753, ac_3m 0.563, ac_6m 0.403, ac_12m 0.283, top_third_kept_1m 0.696, tenure_mean_months 3.24, tenure_median_months 2 |
| `nearness_spreads_the_names` | trace | Nearness separates the names most of the time | interquartile range below 3 percentage points on more than half of the month-ends | holds — median IQR 8.0 pp | iqr_median 0.0801, iqr_p10 0.0342, share_months_iqr_below_3pp 0.0772, share_within_2pct_median 0.133, n_month_ends 298 |
| `p7_rank_ic_next_month` (P7) | returns | Baskets nearer their high earn more over the next month (P7-1) | mean rank IC <= 0 | holds — mean rank IC +0.0228 (t 1.23), train to 2021-12-31 | ic_mean 0.0228, t 1.23, n 252, p_value 0.109, bh_adjusted_p 0.109, n_family_specs 1, research_clock 2021-12-31, ledger_id 28 |
| `p7_beyond_momentum` (P7) | returns | Part of it is not in the 12-1 past return (P7-2) | mean rank IC <= 0: nearness adds nothing to 12-1, so the screen's momentum baseline cannot be beaten | undecided — mean rank IC +0.0041 (t 0.24), under half of P7-1 | ic_mean 0.0041, t 0.239, n 251, p_value 0.405, bh_adjusted_p 0.405, n_family_specs 2, research_clock 2021-12-31, ledger_id 29, half_of_p7_1 0.0114 |
| `defensive_at_the_top_after_a_fall` | failure:bear_rebound | After a fall the baskets near their high are the low-beta ones, so a rebound hurts the top third | the gap inside is within +-0.1 (the crash exposure is not there) | holds — top-minus-bottom beta -0.33 inside, -0.16 outside | gap_inside_either -0.332, gap_equity_bear -0.368, gap_bear_rebound -0.288, gap_outside -0.158, months_inside 36, months_bear_rebound 16 |
| `calm_markets_flatten_the_rank` | failure:low_vol | In calm bull markets most baskets sit near their highs and the rank says little | interquartile range not smaller inside low_vol | holds — IQR inside low_vol is 0.66 times the IQR outside | iqr_in 0.0651, iqr_out 0.0991, within2_in 0.402, within2_out 0.129, months_in 99, iqr_ratio 0.657 |
| `shocks_turn_nearness_into_beta` | failure:high_vol | In a volatility shock nearness becomes a beta read | not more negative inside (difference above -0.1) | holds — rank corr with beta -0.24 inside high_vol vs outside | rho_beta_in -0.471, rho_beta_out -0.227, months_in 58, diff -0.244 |
| `themes_crowd_the_top_in_a_rush` | failure:mania | A theme lifted to its high by a speculative rush is at its peak | the ratio never exceeds 1.5 (no rush shows in the rank, the condition does not bite here) | holds — ratio above 2 in 10 month-ends (peak 2.85) | ratio_max 2.85, ratio_median 0.683, months_over_2 10, months_over_2_with_5_alive 5, years_over_2 [2003, 2009, 2020], years_over_2_with_5_alive [2020] |
<!-- eda-checks:end -->

Notes on reading the table:

- For a failure row, "holds" means the failure condition shows in the data: the risk is real for
  a book built on this rank.
- `volume_jumps_at_the_high`: a pooled regression of abnormal log dollar volume on fresh-crossing
  dummies for day 0 and day +1, with dummies for the decile of the day's absolute return (within
  each ETF), ETF fixed effects, and standard errors clustered by date (388,764 ETF-days).
- The P7 $t$ uses the tool's Newey-West lag equal to the horizon (21) on a monthly series, which is
  conservative. The numbers are as recorded in the ledger.
- **First run, superseded.** The plan's P1 check (as-traded close against the total-return index)
  found after the first descriptive run that the lake's `close` is not split-adjusted: 35 ETF-days
  on 31 ETFs, for example the iShares splits of 2005-06-09 and OIH's 1:20 reverse split in 2020.
  The amendment of 2026-12-02 split-adjusts the price. It was committed before the rerun and
  before either P7 look, and neither look ever ran on the unadjusted price. The first run's
  numbers are in `eda_results_run1_superseded.json`. No status changed between the two runs, and
  no number moved by more than 0.01, apart from `themes_crowd_the_top_in_a_rush` (11 → 10
  month-ends above 2).

## 3. Standard panels

- **P1 signal and input audit:**
  - Coverage: all 77 ETFs run to 2025-09-30 with no interior gaps, no duplicate columns and no
    missing volume. First prices run from 2000-01-03 (SPY and the sector SPDRs) to 2016-09-13.
  - Splits: the lake `close` is as traded and is not split-adjusted. On 35 ETF-days the close
    moved by a factor outside $[0.70, 1.40]$ of the day's total return. The gap between splits
    and ordinary days is wide: no day falls in 0.60–0.70 or in 1.03–1.50. 3,166 days have the
    close below the total return by up to 23%: these are distributions (the deepest is EWC on
    2000-08-24, the same day as the other iShares country funds' distributions). They stay in
    the price, as the plan intends (amendment, plan §6).
  - The score: the cross-sectional mean of nearness is persistent but stationary (ACF 0.90 at 21
    sessions, 0.70 at 63; ADF $p$ 0.002). Pooled, the median nearness is 0.93, the minimum 0.18
    (oil services and miners in 2008 and 2020), and 6.6% of ETF-days sit at a 52-week high.
  - Calendar: abnormal dollar volume is lower on Mondays and Fridays and at quarter-ends
    ($\lvert t \rvert$ 3.8–4.2). Fresh crossings are spread over the week, so this does not drive
    the who row.
- **Measured breadth** (month-ends at which an equity pick has the 252 sessions of prices that
  nearness and 12-1 momentum need). The count by year:

  | year | 2001 | 2002 | 2005 | 2007 | 2008 | 2010 | 2012 | 2015 | 2017 | 2018 → |
  |---|---|---|---|---|---|---|---|---|---|---|
  | names (lowest in the year) | 22 | 32 | 40 | 45 | 55 | 59 | 66 | 74 | 76 | 77 |

  On average there are **59.6** names per month-end over the training period (2001–2021) and
  **62.2** over 2001–2025-09. 253 training month-ends have 5 or more names.
- **P4 events, regimes and change over time:**
  - Event anchors: 15 of 20 verified on SPY.
  - By regime (daily), mean nearness is 0.67 inside `equity_bear` against 0.90 outside, and 0.94
    inside `low_vol` against 0.85 outside.
  - The cross-sectional interquartile range is 12.5 pp in `equity_bear`, 11.6 in `high_vol` and
    6.5 in `low_vol` (8.4–9.9 outside each).
  - The share of names at a fresh high is close to zero in `equity_bear` (0.01%), against 0.9% a
    day in `low_vol`.
  - `post_2021` is no different (mean nearness 0.89 against 0.88).
  - The weekly interquartile range is not stable (CUSUM $p$ 0.026). Its mean breaks in 2002-06,
    2003-06 and 2007-11.
  - The 252-session rolling mean of nearness runs from 0.59 (2009) to 0.97.

  ![Nearness and its spread](eda_assets/p4_nearness_dispersion.png)

- **P8 redundancy:** month-end rank correlations with 12-1 momentum 0.49 ($t$ 8.9; above 0.5 in
  absolute value on 57% of month-ends), with 63-session inverse volatility 0.53 ($t$ 21.5; 67%),
  and with 252-session beta −0.27 ($t$ −8.7). Residual share after all three: **0.40**.
- **P5 (used):** rank persistence and leader tenure are in `rank_persists_past_the_hold`.
  `tercile_spread` was not used, as the plan says.
- **P2, P3, P6:** not used (reasons in the plan).

## 4. Failure conditions

| condition | proxy | found? | evidence |
|---|---|---|---|
| momentum crash: after a fall the top third is the defensive third, and a rebound hurts it | `bear_rebound` (and `equity_bear`) | **yes** | the top third's trailing beta is 0.33 below the bottom third's inside either regime (36 month-ends; 0.29 below inside `bear_rebound`), against 0.16 below outside |
| calm bull market: the rank hardly separates the names | `low_vol` | **yes** | the interquartile range of nearness is 0.66 times its value outside (6.5 pp against 9.9); 40% of names sit within 2% of their high, against 13% |
| volatility shock: nearness becomes a beta read | `high_vol` | **yes** | rank correlation of nearness with beta is −0.47 inside (58 month-ends) against −0.23 outside |
| speculative rush in a theme | not measurable ex ante; the 13 fixed thematic funds' share of the top third over their share of names | **yes, once with enough funds** | the ratio is above 2 at 10 month-ends (2003, 2009, 2020). Only the 2020 cases have 5 or more thematic funds alive, so the earlier ones rest on 1 to 4 funds. Median ratio 0.68 |

All four failure conditions show in the data. Each one also weakens a momentum book: a top third
that is low-beta after a fall is exactly the momentum crash.

## 5. Spec choices

None: this EDA recommends no spec. If the lead overrides that, the evidence says:

- universe: the 77 equity picks, cross-sectional (breadth about 60 in the training period);
- monthly rebalance, 21-session horizon (rank autocorrelation 0.75 at one month, so the 30-day
  hold is not binding);
- the binding test is beating the 12-1 momentum baseline. A spec should state that its hypothesis
  is the increment over momentum (P7-2), not the raw rank.

## 6. Prior and power

- **Written prior (before any data, G2):** rank IC 0.015–0.025, central 0.018. P7-1 came out at
  0.023, inside it.
- **Power** (`python -m alpha_research.lead power --test screen --scope cross_sectional
  --n-trials 3`, UP-26 rule set 2 screen table; `n_trials` 3 = the two looks plus the spec):

  | IC | `theme104` | `track_a` |
  |---|---|---|
  | 0.018 (prior) | 0.226 | 0.182 |
  | 0.023 (P7-1, training) | 0.370 | 0.275 |
  | 0.004 (P7-2: the increment over 12-1) | 0.056 | 0.054 |

  The measured breadth (about 60) lies between `track_a` (18) and `theme104` (104), nearer
  `theme104`.
- The power table covers only the IC gate. A cross-sectional screen must also beat each baseline's
  mean IC and show a positive spanning alpha (rule set 1, kept by rule set 2). With 60% of the rank
  explained by momentum, inverse volatility and beta, and an increment over momentum of 0.004, that
  part is the binding one. Its power is the third row: about 0.06, under the 0.20 a trial slot
  needs.
- One-sign check: a cross-sectional rank among equity funds only, so the shared drift cancels.
  But the rank leans to low-volatility funds (0.53), so a long-only top third is partly a
  low-volatility book.

## 7. Predictive looks

Predictive looks: 2

Both read the training period only, to 2021-12-31 (DX52). Both were run once, by
`python -m knowledge.shared.eda run` through `predictive.run_look`, in family `xs_momentum`,
evidence tier `novel`. Records are in [p7_looks.json](p7_looks.json).

| look | question | clock | statistic | ledger row |
|---|---|---|---|---|
| P7-1 | does the month-end nearness rank across the theme pool's equity ETFs predict the next month's total return (mean rank IC), horizon 21 sessions, cross_sectional | 2021-12-31 | mean rank IC +0.0228, $t$ 1.23, $p$ 0.109, BH $p$ 0.109, 252 month-ends | 28 |
| P7-2 | does the part of the nearness rank not explained by the 12-1 momentum rank predict the next month's total return (mean rank IC), horizon 21 sessions, cross_sectional | 2021-12-31 | mean rank IC +0.0041, $t$ 0.24, $p$ 0.405, BH $p$ 0.405 (2 family specs), 251 month-ends | 29 |

## 8. Conclusion

Recommendation: close
Reason: The volume trace and the pressure link are supported (dollar volume +15% on a fresh 52-week high, $t$ 10.5; +4.2% just below the high, $t$ 10.0), but nearness is not its own trait across these ETFs (rank correlation 0.49 with 12-1 momentum and 0.53 with inverse volatility, residual share 0.40), and the part beyond 12-1 momentum predicts nothing (P7-2 rank IC +0.0041, $p$ 0.41). The screen must beat the momentum_12_1 baseline, so a spec would spend a trial at about 0.06 power (`lead power` at IC 0.004: 0.056 `theme104`, 0.054 `track_a`). The only reopening worth a card is a different question: nearness as a crash filter on a momentum book (conditional test), or ETF flow data that shows the anchored selling directly.
Concluded: 2026-12-02
Lead decision: close (lead, 2026-12-02)
