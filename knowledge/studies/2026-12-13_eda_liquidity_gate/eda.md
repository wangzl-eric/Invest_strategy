# EDA — IDEA-093 gate the whole base book when everyone needs dollars at once

*2026-12-13 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** older_years_usable (trace), who_funds_cut (who), dollar_as_traded (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `coverage` | trace | The inputs cover the years the plan names, without gaps, and a signal sees a FRED value one day late | an input starts later than the plan says, or a row shows a FRED value of its own day | holds — a missing volume or range blanks only sign 4 of that fund | gates_judged_from 2008-06-06, first_days SPY 1993-02-01, IWM 2000-05-30, EFA 2001-08-28, EEM 2003-04-15, EWJ 1996-03-19, SHY 2002-07-31, IEF 2002-07-31, TLT 2002-07-31, TIP 2003-12-08, LQD 2002-07-31, HYG 2007-04-12, EMB 2007-12-20, GLD 2004-11-19, SLV 2006-05-01, USO 2006-04-11, DBA 2007-01-08, GSG 2006-07-24, VIXCLS 1993-01-04, VXVCLS 2007-12-04, DTWEXBGS 2006-01-02, DFF 1993-01-01, DTB3 1993-01-04, BAA10Y 1993-01-04, DFII10 2003-01-02, T10YIE 2003-01-02, DGS10 1993-01-04, WRESBAL 2002-12-18, SP500 1993-01-05, US5 1993-01-05, US10 1993-01-05, US20 1993-01-05, GOLD 1993-01-05, COPPER 1995-09-05, CRUDE_W 1993-01-05, DX 1993-01-05, seen_ret none, seen_open none, seen_high none, seen_low none, seen_volume EMB 1, unseen_ret none, unseen_open none, unseen_high none, unseen_low none, unseen_volume none, fred_longest_gap_days_seen 7, fred_longest_gap_days_unseen 7, rows_that_show_yesterdays_VIX 1, rows_equal_to_todays_VIX 0.0041 |
| `episode_counts` | returns | Squeezes are rare but there is more than one in the unseen years (plan §6: 5 to 12 seen, 1 to 4 unseen) | fewer than two in the unseen years: no final run on them can ever pass | undecided — from the unseen and the older years only these counts were read | D1_2008_2021 4, D1_days_2008_2021 30, D1_2022_2025 3, D1_1993_2007_older_label 1, D2_2008_2021 34, D2_2022_2025 12, sessions 3516 seen, 929 unseen, 3623 older |
| `more_than_bad_luck` | returns | There are more squeezes than calm markets with the same correlations and tails would show by accident | D1's count for 2008 to 2021 is at or below the mean of the simulated calm markets | undecided — correlations and tails of 2008 to 2021 were used for all three windows, because only counts may be read elsewhere | seen_counted_vs_by_accident 4 vs 3.8  (80% range 1 to 6), unseen_counted_vs_by_accident 3 vs 1.0  (80% range 0 to 2), older_counted_vs_by_accident 1 vs 2.9  (80% range 1 to 5), chance_of_at_least_the_seen_count 0.536, tail_dof 4.9 (older label 5.3) |
| `older_years_usable` | trace | The version of the five signs that can be built for 1993 to 2007 raises the same alarms as the full one | fewer than 70% of the alarms have one of the other version within ten sessions, in either direction | **refuted** — signals only, 2008 to 2021 | five_full_found_in_older 0.5, five_older_found_in_full 0.2, five_alarms_full_vs_older 4 vs 10, pair_full_found_in_older 0.5, pair_older_found_in_full 0.62, pair_alarms_full_vs_older 28 vs 21, rank_correlation_of_the_averages 0.88, squeezes_2008_2021_D1_vs_older_label 4 vs 3 |
| `power_measured` | returns | A single final run on years nobody has looked at can tell a gate that catches 40% of squeezes from luck | pass probability under 0.10 even with 1993 to 2007 added to 2022 to 2025 (stop 1 of the plan) | holds — averaged over the prior (40%, 20% to 60%); luck from alarms moved to random dates, the true overlap is not read | squeezes_2022_2025 3, squeezes_with_1993_2007 4, judged_for_the_luck_rate 4, luck_rate_pair 0.196, luck_rate_five 0.031, pass_2022_2025_planned 0.082, pass_with_older_planned 0.205, needed_planned 3 of 3; 3 of 4, pass_2022_2025_pair 0.082, pass_with_older_pair 0.041, needed_pair 3 of 3; 4 of 4, pass_2022_2025_five 0.36, pass_with_older_five 0.515, needed_five 2 of 3; 2 of 4 |
| `who_funds_cut` | who | Asset managers cut stocks and Treasuries in the same weeks | the median change of either is zero or above | **refuted** — two weeks from the last Tuesday report; net long over open interest | stocks_median_change_sd -1.68, stocks_each_squeeze_sd -2.2, -0.2, -1.1, -3.5, treasuries_median_change_sd 1.3, treasuries_each_squeeze_sd +2.1, +0.4, -0.7, +2.3 |
| `who_fund_volume` | who | The bond funds change hands far more than usual | median volume ratio at or below 1.1 | holds — every sale has a buyer: weak evidence of forced selling | median_ratio 2.47, each_squeeze 2.5, 1.7, 2.5, 3.5, median_all_days 1.15, share_of_all_days_above_the_median_squeeze 0.013 |
| `pressure_slow_bonds_fall_most` | pressure | Bonds that are harder to sell lose more than Treasuries of the same duration | at least three of the four funds lose more in at most half of the squeezes | holds — for LQD and HYG partly built into the label (the Baa spread widens) | share_of_squeezes 1, LQD_median_gap_pct -4.7, HYG_median_gap_pct -5.2, EMB_median_gap_pct -4.7, TIP_median_gap_pct -1.6, EMB_and_TIP_lose_more 4 and 4 of 4, IEF_ten_sessions_pct +1.6, +0.5, -1.4, +2.4 |
| `pressure_dealers_step_back` | pressure | Trading the funds costs more: more price move per dollar traded, wider ranges | price impact or the range-based spread is not above its level of the 63 sessions before | undecided | impact_median_ratio 1.39, impact_each 0.8, 1.5, 1.3, 2.6, range_spread_median_ratio 1.34, range_spread_each 0.9, 1.2, 1.5, 3.3 |
| `trace_separate_signs` | trace | The five readings are separate signs, not one sign measured five times | mean rank correlation between the readings at or above 0.8 | holds — signal only | mean_rank_correlation 0.22, highest protection and credit 0.35, share_of_sessions_average_at_0.80 0.0099, highest_average 0.93 |
| `trace_rare` | trace | Signs read together are rarely all high | the pair or the five signs raise more than four alarms a year or are out on more than 15% of sessions | undecided — signal only, 2008-06-06 to 2021-12-31 | vix 31 alarms, 2.3 a year, median 10 sessions, out 14.5% of sessions, pair 28 alarms, 2.1 a year, median 13 sessions, out 12.0% of sessions, five 4 alarms, 0.3 a year, median 14 sessions, out 2.1% of sessions |
| `trace_vix_alone` | trace | Most alarms of the VIX curve stand alone | the pair and the five signs are also on during at least 80% of them | undecided — signal only | vix_alarms 31, also_the_pair 0.65, also_the_five 0.06 |
| `fail_rate_shock` | failure:rates_rising | When yields jump nobody has to sell, so the readings stay low | reported, not judged | holds | average_reading_while_yields_jump 0.44, average_reading_otherwise 0.47, share_of_sessions_with_a_yield_jump 0.1, squeezes_that_begin_in_a_yield_jump 0 of 4 |
| `fail_rescue` | failure:qe_expanding | The central bank supplies the cash while the gate is still out | reported, not judged | undecided — signal only | pair_sessions_to_the_buy_back median 13, longest 47, pair_buy_backs_while_the_Fed_expands 0.5, five_sessions_to_the_buy_back median 14, longest 39, five_buy_backs_while_the_Fed_expands 0.75, share_of_sessions_the_Fed_expands 0.45 |
| `fail_from_calm` | failure:low_vol | Some squeezes start in a calm market, before any sign can rise | reported, not judged | undecided — label only | squeezes_that_begin_with_VIX_under_15 2 of 4, share_of_sessions_with_VIX_under_15 0.34 |
| `fail_dollar_falls` | failure:dollar falls | Falls of the same kind in which the dollar drops are fewer than the squeezes | reported, not judged | holds — label only | episodes_with_a_falling_dollar 2, squeezes 4, by_year 2008, 2013 |
| `label_is_the_book` | returns | The mix loses when the base book loses | daily correlation with the plain core below 0.70 (the work stops and goes to the lead) | holds — the plain core has saved weights only from February 2012 (the plan said 2004) | core_daily 0.88, core_ten_sessions 0.9, core_from 2012-03-01, trend_daily 0.7, trend_ten_sessions 0.75, trend_from 2008-01-02, mix_volatility_pct 11.2 |
| `dollar_as_traded` | trace | A live gate can see the dollar in time: the index follows currencies that trade all day | rank correlation with the futures below 0.9, or more than one alarm in ten changes with the Fed's release days | **refuted** — futures from 2010-06-07; six currencies at equal weight | rank_correlation_with_currency_futures 0.879, pair_alarms_lost_or_moved 9 of 28, pair_alarms_by_release_days 25, five_alarms_lost_or_moved 2 of 4, five_alarms_by_release_days 2 |
| `cost_per_round_trip` | returns | Stepping out of the whole book and back costs little against a squeeze of 4% or more | reported, not judged | holds — bp of the book; median over the alarms | cost_table etf_screen_costs_20261207.csv, one_way_bp 2.0 to 5.8, mix_pair_bp_1x 13.5, mix_pair_bp_3x 40.4, core_pair_bp_1x 3.7, core_pair_bp_3x 11, trend_pair_bp_1x 1.5, trend_pair_bp_3x 4.5, mix_pair_yearly_bp_3x 85.7, mix_five_bp_1x 11.2, mix_five_bp_3x 33.5, core_five_bp_1x 3.8, core_five_bp_3x 11.3, trend_five_bp_1x 1, trend_five_bp_3x 3, mix_five_yearly_bp_3x 9.7, gross_of_the_mix 3.6 |
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit:**
- **P4 events, regimes and change over time:**
- **P8 redundancy:**

## 4. Failure conditions

Each failure condition found, with its proxy from `alpha_research/signals/regimes.py` or why it
cannot be measured.

## 5. Spec choices

Scope, main horizon, rebalance, universe, each with the evidence behind it.

## 6. Prior and power

Expected effect, rough power, one-sign check; the spec's `# Prior:` / `# Power:` quote this.

## 7. Predictive looks

Predictive looks: 0

A look reads the training period only, to 2021-12-31 (DX52). For each look: the question, its
clock, the statistic and the ledger row.

## 8. Conclusion

Recommendation: spec | conditioner | narrow | close
Reason: which links of the chain the data supported or refuted, and why that leads here.
Concluded: YYYY-MM-DD
Lead decision: pending

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.
