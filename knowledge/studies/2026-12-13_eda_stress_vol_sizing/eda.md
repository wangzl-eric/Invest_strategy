# EDA — IDEA-090 sizing credit, EM debt and TIPS on a stress volatility

*Not run. The plan is written and nothing below has been filled in.*

*2026-12-13 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** pressure_jump_is_theirs (pressure), trace_calm_hides_it (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_trade_in_stress` | who | Holders rush to trade the four when the jump comes | volume ratio of the jump months under 1.2 in two or more funds | holds — 4 of 4 funds at 1.5 or more, 0 under 1.2; medians LQD 1.37, HYG 1.99, EMB 1.54, TIP 1.62 | LQD_jump_months 1.51, HYG_jump_months 2.15, EMB_jump_months 1.95, TIP_jump_months 1.72, LQD_other_months 1.15, HYG_other_months 1.18, EMB_other_months 1.28, TIP_other_months 1.24 |
| `pressure_jump_is_theirs` | pressure | The volatility of the four jumps by more than that of liquid assets | median of the four at or below the median of SPY, IEF and GLD | **refuted** — four / liquid 1.00 (expected 1.25 or more); with spring 2020 1.01 | p95_J_LQD 1.46, p95_J_HYG 2.08, p95_J_EMB 1.89, p95_J_TIP 1.45, p95_J_SPY 1.84, p95_J_IEF 1.55, p95_J_GLD 1.68, four_median 1.68, liquid_median 1.68, ratio 1, ratio_with_spring 1.01 |
| `trace_calm_hides_it` | trace | The calmer the last quarter, the larger the surprise, and more so for the four | not more negative than the liquid three in two or more of the four | **refuted** — 4 of 4 negative, 0 of 4 more negative than the liquid median -0.35 | rank_corr_LQD -0.31, rank_corr_HYG -0.33, rank_corr_EMB -0.3, rank_corr_TIP -0.28, rank_corr_SPY -0.35, rank_corr_IEF -0.2, rank_corr_GLD -0.35, liquid_median -0.35 |
| `trace_peak_covers` | trace | The worst stretch so far covers most later months | share of month-ends covered under 95% | holds — S covers 100.0%, sigma 59.2%; nearly true by construction. Before autumn 2008: LQD 91% of 70, HYG 85% of 13, EMB 60% of 5, TIP 91% of 53 | covered_LQD 1, covered_HYG 1, covered_EMB 1, covered_TIP 1, pooled_S 1, pooled_sigma 0.592 |
| `trace_longer_memory` | trace | Autumn 2008 was not beyond memory for credit; only the funds were too young to remember | ratio under 0.5 on the Baa record | holds — Baa from 1993 0.65, LQD's own 0.19 | ratio_baa_from_1993 0.65, ratio_lqd_own_record 0.19, baa_first_day 1993-01-05, baa_peak_day 1994-06-17, lqd_peak_day 2008-02-20 |
| `trace_standing_cut` | trace | The rule is a standing cut, not a timing rule | mean g at or above 0.8 | holds — mean g 0.20; a constant accounts for 73% of its sum of squares | mean_g_LQD 0.17, mean_g_HYG 0.16, mean_g_EMB 0.18, mean_g_TIP 0.29, below_half_LQD 0.99, below_half_HYG 0.96, below_half_EMB 0.97, below_half_TIP 0.92, mean_g 0.2, constant_share 0.73 |
| `returns_paid_for_stress` | returns | For the stress they carry the four pay no more than stocks or Treasuries | median of the four above SPY by a quarter or more | holds — four median 0.096, SPY 0.157; with spring 2020 also out of S: 0.096 against 0.157 | return_over_S_LQD 0.085, return_over_S_HYG 0.095, return_over_S_EMB 0.097, return_over_S_TIP 0.103, return_over_S_SPY 0.157, return_over_S_IEF 0.118, return_over_S_GLD 0.162, sharpe_LQD 0.4, sharpe_HYG 0.45, sharpe_EMB 0.45, sharpe_TIP 0.31, sharpe_SPY 0.61, sharpe_IEF 0.22, sharpe_GLD 0.48 |
| `fail_first_run` | failure:vol_spike | A fund's first run finds nothing in its memory | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。S known on 2008-08-29 was 9% to 58% of what came | S_over_came_LQD 0.19, S_over_came_HYG 0.18, S_over_came_EMB 0.09, S_over_came_TIP 0.58, age_years_LQD 6.1, age_years_HYG 1.4, age_years_EMB 0.7, age_years_TIP 4.8 |
| `fail_rate_shock` | failure:rates_rising | In a rate shock volatility does not jump, so a stress volatility measures the wrong thing | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。median J 0.88 inside against 0.92 outside (average of the four; 28 month-ends inside) | median_J_inside_LQD 0.91, median_J_inside_HYG 0.88, median_J_inside_EMB 0.88, median_J_inside_TIP 0.84, median_J_outside_LQD 0.94, median_J_outside_HYG 0.87, median_J_outside_EMB 0.91, median_J_outside_TIP 0.98 |
| `fail_long_calm` | failure:low_vol | In long calm markets the rule holds the least and gives up the carry for years | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。mean g 0.15 inside low_vol against 0.27 outside; longest run with all four under 0.5: 100 months | mean_g_inside_LQD 0.14, mean_g_inside_HYG 0.1, mean_g_inside_EMB 0.13, mean_g_inside_TIP 0.24, mean_g_outside_LQD 0.23, mean_g_outside_HYG 0.23, mean_g_outside_EMB 0.25, mean_g_outside_TIP 0.36, longest_run_months_all_below_half 100 |
| `fail_backstop` | failure:qe_expanding | When the central bank buys, a run ends sooner and the old peak overstates the risk | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。13 runs inside qe_expanding, 14 outside | runs_inside_qe 13, median_sessions_inside 21, runs_outside_qe 14, median_sessions_outside 21, runs_in_spring_2020 5, median_sessions_spring_2020 60 |
| `coverage` | failure:coverage | The inputs cover the window | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。210 month-ends, 2008-03-31 to 2025-08-29; 206 used for J, 207 for levels | first_S_LQD 2002-10-31, first_S_HYG 2007-07-31, first_S_EMB 2008-03-31, first_S_TIP 2004-03-31 |
| `rest_of_book` | failure:rest_of_book | What fills the space the four leave | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。median over 2008-03-31 on: stock sleeve from 17% to 31% of forecast risk | stock_risk_share_before 0.17, stock_risk_share_after 0.31, cash_after 0.45, cash_before 0.11, forecast_vol_before 0.031, forecast_vol_after 0.018 |
| `overlap_with_gate` | failure:overlap_with_gate | Is anything left for the VIX-curve gate on the same four funds (goal G118) | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。median weight of the four 41% before the rule, 8% after | four_weight_before 0.41, four_weight_after 0.08 |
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
