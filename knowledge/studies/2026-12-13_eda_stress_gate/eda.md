# EDA — IDEA-089 VIX-inversion gate on the credit and inflation-linked sleeves

*2026-12-13 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** pressure_vol_rises (pressure), p7_in_minus_out (returns).
> **Failure conditions not found in the data:** power_measured (power_measured).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_abnormal_volume` | who | Holders trade for cash when the gate turns on | median ratio < 1.2 | undecided — a volume jump has a buyer for every seller: weak evidence of forced selling | median_ratio 1.3, quartiles 1.13 to 1.58, median_all_other_days 1.13, episodes 38 |
| `who_weight_at_stake` | who | The base book still holds these sleeves when the gate turns on | median weight < 10% of NAV | holds — effective weights of the recorded run, after its own trend gate; the run ends 2025-03-25 | median_weight 0.193, quartiles 0.032 to 0.281, median_all_days 0.227, share_under_5pct 0.28, episodes 40 |
| `pressure_vol_rises` | pressure | Volatility of the four ETFs rises after the gate turns on | median ratio < 1.2 | **refuted** — volatility only, training period; no mean return is read here | median_ratio 0.91, quartiles 0.66 to 1.34, median_all_other_days 0.85, episodes 31 |
| `trace_signal_order` | trace | The inversion is the earliest of the signals a daily book could use | gate-on no later than VIX 30 in under half of the episodes that reached VIX 30 | undecided — looked for from the first inverted close to the re-entry row | share_first_or_tied_vs_vix30 0.53, episodes_with_vix30 19, share_first_or_tied_vs_realised_vol 1, episodes_with_realised_vol_stress 5, trend_gate_level_at_on_median 0.33, episodes_trend_gate_already_zero 8, episodes 41 |
| `trace_round_trips` | trace | The gate trades only in stress | > 6 round trips a year, or out > 25% of sessions | holds | round_trips 41, years 17.8, a_year 2.31, share_of_sessions_out 0.137, sessions_out_median 10, sessions_out_max 77, out_again_within_10_sessions 8 |
| `p7_after_gate_on` (P7) | returns | The four sleeves lose against cash in the 10 sessions after the gate turns on (P7-1) | slope <= 0 | undecided — positive = the gate helps; other days' 10-session excess return minus that after a gate-on row; training period to 2021-12-31 | slope_bp 25.7, t 0.79, p_hac 0.214, p_placebo 0.138, p_episodes 0.229, episodes 33, rows 3465, slope_bp_with_2020_03 44.8, t_with_2020_03 1.23, slope_bp_without_2008_too -0.3, ledger_id 52 |
| `p7_in_minus_out` (P7) | returns | The sleeves earn less on the days the gate is out than on the days it is in (P7-2) | slope <= 0 | **refuted** — positive = the gate helps; daily excess return while in minus while out; training period to 2021-12-31 | slope_bp -0.2, t -0.07, p_hac 0.528, p_placebo 0.549, p_episodes 0.971, episodes 33, rows 3483, slope_bp_with_2020_03 0.7, t_with_2020_03 0.18, slope_bp_without_2008_too -0.8, ledger_id 53 |
| `p7_book_contribution` (P7) | returns | Something is left for the gate to add to the recorded base book, whose trend gate already cuts these sleeves (P7-3) | slope <= 0 | undecided — positive = the gate helps; daily NAV contribution of the book's own four weights, in minus out; training period to 2021-12-31 | slope_bp 0.4, t 0.9, p_hac 0.183, p_placebo 0.124, p_episodes 0.555, episodes 33, rows 3483, slope_bp_with_2020_03 0.7, t_with_2020_03 0.82, slope_bp_without_2008_too 0.2, ledger_id 54 |
| `fail_rates_rising` | failure:rates_rising | A slow rate shock does not invert the VIX curve, so the gate stays in | - (reported) | holds — signal only | 2013_may_sep_gate_on 0, 2013_may_sep_out 0 of 106 sessions, 2022_gate_on 3, 2022_out 26 of 251 sessions, rates_rising_sessions_out_share 0.07, all_sessions_out_share 0.137 |
| `fail_v_shaped_scare` | failure:V-shaped scare | Many alarms are short scares that end before anyone is forced to sell | - (reported) | holds — known only afterwards, so it cannot be used at the gate-on row | episodes_vix_never_30 22, share 0.54, episodes_vix_40_or_more 9, episodes 41 |
| `fail_no_warning` | failure:vol_spike | In a jump the loss is already taken when the second inverted close prints | - (reported) | undecided — returns from the 21-session high to the close of the gate-on row, all before the trade | share_vix_peak_already_seen 0.44, composite_before_median -0.0081, composite_before_worst -0.0531, spy_before_median -0.0497, share_of_gate_on_rows_in_vol_spike 0.54, episodes 41 |
| `fail_policy_backstop` | failure:qe_expanding | A backstop ends the run while the gate is still out | - (reported) | undecided — signal only; the price missed is in the round trips of P7-2 | sessions_vix_peak_to_reentry_median 7, quartiles 6 to 13, out_sessions_in_qe 0.44, all_sessions_in_qe 0.37 |
| `coverage` | failure:coverage | The inputs cover the window and row t shows the close of t-1 | - (reported) | holds — FRED carries a VIX value, and no VIX3M, on some exchange holidays since 2022; the next session shows it | window 2007-12-20 to 2025-09-30, sessions 4472, sessions_to_2021 3533, first_price LQD 2002-07-30, HYG 2007-04-11, EMB 2007-12-19, TIP 2003-12-05, last_price 2025-09-30, dtb3 2002-01-03 to 2025-09-30, vix_missing 0, vix3m_missing 0, ties 1, inverted_closes 464, row_t_shows_the_last_close_before_t True, rows_showing_a_holiday_vix 26, rows_showing_a_holiday_vix3m 0, gate_sessions_that_move_without_holiday_values 0, datasets yfinance/bars/etf_us/1d WARN; fred/macro/global/native WARN |
| `filter_counts` | failure:filter_counts | The count of trades against the fixed filter (the rule does not change) | - (reported) | holds — counts only | in1_out3 81 trips, 15.3% out, in1_out5 69 trips, 18.7% out, in1_out10 55 trips, 25.5% out, in2_out3 46 trips, 11.1% out, in2_out5 41 trips, 13.7% out, in2_out10 34 trips, 19.0% out, in3_out3 29 trips, 8.9% out, in3_out5 27 trips, 10.7% out, in3_out10 24 trips, 14.6% out |
| `cost_per_round_trip` | failure:cost_per_round_trip | What a round trip costs | - (reported) | holds — per unit of the four sleeves; two one-way trades | one_way_bp LQD 2, HYG 2, EMB 2, TIP 2, cost_table etf_screen_costs_20261207.csv, round_trip_bp_1x 4, round_trip_bp_3x 12, range_multiple_on_trade_days_median 1.3, round_trip_bp_range_scaled_median 5.4, round_trip_bp_range_scaled_max 14, round_trip_bp_range_scaled_2020_03 9.4, yearly_bp_of_the_sleeves_3x 27.7 |
| `power_measured` | failure:power_measured | Pass probability at the unit of analysis (crisis months) | under 0.20 | **refuted** — fixed formula of plan §6; months inside one episode are not independent, so this is an upper reading | crisis_months 22, episodes_of_months 15, months_with_the_gate_out 13, pass_at_prior_k4 0.108, pass_averaged_k4 0.137, pass_at_prior_k5 0.092, pass_averaged_k5 0.12, prior_d 0.2 |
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
