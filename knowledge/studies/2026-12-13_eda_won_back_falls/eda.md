# EDA — IDEA-091 a fall that is half won back stays out of the book's risk window

*Not run. The plan is written and nothing below has been filled in.*

*2026-12-13 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** trace_better_forecast (trace), returns_at_stake (returns).
> **Failure conditions not found in the data:** realised_above_target (realised_above_target).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_trade_in_falls` | who | Holders rush to sell what the book holds | volume ratio under 1.1 for three or more of the six | holds — 6 of 6 at 1.3 or more, 0 under 1.1; medians SPY 1.21, LQD 1.20, EMB 1.29, TIP 1.33, IEF 1.23, GLD 1.12 | SPY_falls 1.43, LQD_falls 1.33, EMB_falls 1.47, TIP_falls 1.44, IEF_falls 1.59, GLD_falls 1.43, SPY_other 1.06, LQD_other 1.11, EMB_other 1.2, TIP_other 1.14, IEF_other 1.21, GLD_other 1.15, fall_months 50 |
| `pressure_falls_are_broad` | pressure | A balanced book falls this much only when most of it falls together | under 4 of the six fell on average | holds — 5.06 of 6 in falls, 2.17 in windows of the same length elsewhere | fallen_in_falls 5.06, fallen_in_other_windows 2.17, fall_months 50, months_all_six 21 |
| `trace_cut_lasts` | trace | The window cuts the book and keeps it small for a year | back to the old share within three rebalances in half the cases or more | undecided — cut lasts in 47% of 19 months, back within three in 26%; the median month's share is 0.978 times the one before | months 19, lower_for_eleven 0.47, back_within_three 0.26, lower_by_a_tenth_for_eleven 0, median_share_after_over_before 0.978 |
| `trace_better_forecast` | trace | Once half is won back, leaving the month out forecasts risk better; before that, it forecasts worse | won-back months no better in half the cases or more, or no more often better than other falls | **refuted** — leaving the month out forecasts better in 39% of won-back months and 27% of other falls | won_share 0.387, other_share 0.272, won_short_share 0.3, won_short_n 20, won_short_years 8, won_short_error_usual 0.32, won_short_error_new 0.335, won_long_share 0.474, won_long_n 19, won_long_years 7, won_long_error_usual 0.457, won_long_error_new 0.457, other_short_share 0.2, other_short_n 30, other_short_years 13, other_short_error_usual 0.327, other_short_error_new 0.358, other_long_share 0.345, other_long_n 29, other_long_years 12, other_long_error_usual 0.383, other_long_error_new 0.392 |
| `returns_at_stake` | returns | The extra size is worth having | under 5 bp of the book a year without the two known runs | **refuted** — 2.2 bp a year without the two runs, 2.2 bp with them | bp_a_year 2.23, mean_extra_share 0.0137, premium_per_unit 0.0163, months_left_out 20, bp_a_year_with_the_runs 2.23, mean_extra_share_with_the_runs 0.0137 |
| `fail_pause` | failure:equity_bear | In a bear market the rebound is a pause and the run starts again | none written; reported only | undecided — 只记录，事先没有写推翻条件。 not worse inside | inside_months 1, inside_better_share 0.5, inside_error_usual 0.137, inside_error_without 0.137, inside_quarter_above_usual 1, outside_months 19, outside_better_share 0.38, outside_error_usual 0.4, outside_error_without 0.408, outside_quarter_above_usual 11 |
| `fail_rate_shock` | failure:rates_rising | A fall on rising yields goes on after a short rebound | none written; reported only | undecided — 只记录，事先没有写推翻条件。 not worse inside | inside_months 5, inside_better_share 0.4, inside_error_usual 0.415, inside_error_without 0.429, inside_quarter_above_usual 3, outside_months 15, outside_better_share 0.38, outside_error_usual 0.377, outside_error_without 0.383, outside_quarter_above_usual 9 |
| `fail_vol_stays` | failure:high_vol | Prices came back but the daily moves did not shrink (VIX above 25 at the rebalance) | none written; reported only | undecided — 只记录，事先没有写推翻条件。 worse inside | inside_months 7, inside_better_share 0.21, inside_error_usual 0.328, inside_error_without 0.348, inside_quarter_above_usual 5, outside_months 13, outside_better_share 0.48, outside_error_usual 0.42, outside_error_without 0.421, outside_quarter_above_usual 7 |
| `fail_no_hedge` | failure:stock_bond_corr_positive | Stocks and bonds fall together afterwards, so nothing in the core cushions the rest | none written; reported only | undecided — 只记录，事先没有写推翻条件。 not worse inside | inside_months 5, inside_better_share 0.4, inside_error_usual 0.188, inside_error_without 0.201, inside_quarter_above_usual 3, outside_months 15, outside_better_share 0.38, outside_error_usual 0.455, outside_error_without 0.461, outside_quarter_above_usual 9 |
| `coverage` | failure:coverage | Do the inputs cover the window? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | first_rebalance 2005-08-31, last_session 2025-09-30, latest_etf_start 2011-11-16, months 241, VIXCLS_first 1993-01-29, VXVCLS_first 2007-12-05, DTB3_first 1993-01-29, DGS10_first 1993-01-29 |
| `month_list` | failure:month_list | Which months does the rule touch? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | months 238, falls 50, won_back 20, other_falls 30, won_back_years 8, discovery_won_back 0, discovery_other_falls 3 |
| `definition_sensitivity` | failure:definition_sensitivity | Does the count hang on the two round numbers? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | 0.75N_fall 89, 0.75N_third 52, 0.75N_half 44, 0.75N_two_thirds 31, 1N_fall 50, 1N_third 26, 1N_half 20, 1N_two_thirds 15, 1.5N_fall 24, 1.5N_third 11, 1.5N_half 7, 1.5N_two_thirds 5 |
| `realised_above_target` | failure:realised_above_target | Does leaving months out make the book riskier than meant? | above 2.3% volatility means the rule buys its size by running more risk | **refuted** — volatility 2.34% with the rule, 2.28% without, target 2.1% | vol_with 0.0234, vol_without 0.0228, target 0.021 |
| `limits_bind` | failure:limits_bind | Do the risk limits stop the rule? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | gross_with_only 0, cap_with_only 10, gross_without 0, cap_without 59, gross_with 0, cap_with 69, rebalances 242 |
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
