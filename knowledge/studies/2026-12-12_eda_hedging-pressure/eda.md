# EDA — IDEA-061 IDEA-061 hedging pressure across the futures roots

*2026-12-12 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Failure conditions not found in the data:** lean_shrinks_after_2021 (post_2021).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `physical_hedgers_are_net_short` | who | Producers who sell output forward make the producer-merchant class net short in most commodities most of the time | fewer than 10 of 20 roots net short in 60% or more of weeks | holds — 19 of 20 roots have the producer-merchant class net short in 60% or more of weeks | roots_net_short_60pct 19, of 20, median_share_of_weeks 0.98, below_60pct {'BZ': 0.51}, by_class_median_share {'energy': 0.855, 'metals': 0.991, 'grains': 0.937, 'livestock': 1.0} |
| `speculators_and_swap_dealers_absorb_hedging` | pressure | The hedgers' changes are taken by managed money and swap dealers, not by small or other traders | median absorbed share under 0.5 | holds — managed money and swap dealers take a median 0.94 of the hedgers' weekly changes | median_absorbed_share 0.938, median_corr_pm_mm -0.762, median_corr_pm_sd -0.144, roots_absorbed_under_0_5 ['BZ'], by_class_absorbed {'energy': 0.85, 'metals': 0.942, 'grains': 0.824, 'livestock': 1.017}, by_class_corr_mm {'energy': -0.489, 'metals': -0.712, 'grains': -0.874, 'livestock': -0.757}, by_class_corr_sd {'energy': -0.067, 'metals': 0.3, 'grains': -0.264, 'livestock': -0.207} |
| `speculative_capital_leaves_in_crashes` | pressure | The capital that takes the long is limited and leaves in a crash | after-spike mean 4-week change of managed money long no lower than the rest | undecided — managed money long changes by -0.0010 of open interest more after a spike week than otherwise | mean_4wk_change_after_spike -0.0007, mean_4wk_change_other 0.0002, difference -0.001, spike_weeks 138, roots_lower_after_spike 12, of 20 |
| `lean_moves_across_roots` | pressure | The lean is not a fixed ordering of roots; otherwise a sort on it cannot be told from any other fixed trait of the roots | 12-month rank autocorrelation 0.9 or more, or between-root share of rank variance 0.85 or more | undecided — 12-month rank autocorrelation 0.85; 67% of the rank variance is between roots | rank_autocorr {'1m': 0.993, '3m': 0.972, '6m': 0.934, '12m': 0.849}, between_root_share 0.665, months 220 |
| `lean_goes_with_the_curve` | trace | Net-short hedging comes with backwardation, without being carry read again | median 0 or below (no link), or 0.7 or above (carry read again) | holds — median month-end rank correlation of the lean with the curve carry 0.13 | median_rank_corr 0.132, share_positive 0.689, months 183 |
| `lean_is_not_last_years_price` | trace | The lean comes from the hedgers' business, not from last year's price move | absolute median rank correlation with the last 252 sessions' return 0.5 or more | holds — median month-end rank correlation of the lean with the last year's return 0.20 | median_rank_corr 0.203, share_positive 0.733, months 172 |
| `lean_is_not_carry_or_momentum` | trace | The lean is information the base book's carry and trend ranks do not already hold | median residual share under 0.4 | holds — carry rank and 12-1 momentum leave 82% of the lean's rank variance unexplained (median month) | median_residual_share 0.822, median_residual_share_with_class_dummies 0.446, median_rank_corr {'carry_rank': 0.203, 'mom_12_1': 0.212}, months 172 |
| `twenty_roots_are_enough_bets` | returns | The returns the score must rank are independent enough | under 5 effective bets after removing the cross-sectional mean (2010-07 to 2021-12) | undecided — 7.96 effective bets in the 20 roots' monthly returns after removing the cross-sectional mean | bets_xs_train 7.96, bets_raw_train 6.98, bets_xs_to_2025_09 8.5, months_train 138, roots 20 |
| `lean_is_not_a_class_label` | returns | The sort ranks roots, not four asset classes (a class bet holds at most three bets) | median share of the rank variance explained by the class labels 0.7 or more | holds — the four class labels explain a median 44% of the lean's month-end rank variance | median_class_share 0.435, share_months_top7_one_class 0.155, mean_rank_by_class {'energy': 0.292, 'grains': 0.455, 'livestock': 0.624, 'metals': 0.779}, months 220 |
| `producers_and_legacy_commercials_agree` | failure:commercial_mix | The legacy commercial class (the papers' hedgers) measures the same lean as the producer-merchant class | median weekly correlation under 0.5, or 5 or more roots under 0.3 | undecided — weekly legacy and producer-merchant lean correlate at a median 0.78; 2 roots under 0.3 | median_weekly_corr 0.776, roots_under_0_3 {'CL': -0.26, 'NG': 0.24}, median_month_end_rank_corr 0.594, by_class_weekly_corr {'energy': 0.498, 'metals': 0.668, 'grains': 0.85, 'livestock': 0.556} |
| `lean_shrinks_after_2021` | failure:post_2021 | More index and trend capital absorbs hedging cheaply, so the leans narrow | median cross-sectional standard deviation of the lean after 2021 at least as large as before | **refuted** — the cross-sectional spread of the lean after 2021 is 1.13 times its earlier level | median_xs_sd_before 0.243, median_xs_sd_post_2021 0.274, ratio 1.13, months_after 57, mm_gross_share_of_oi_median_root {'before': 0.266, 'after': 0.283} |
| `roots_fall_together_in_bear` | failure:equity_bear | In an equity bear market commodities fall together and the cross-section has less to sort | pairwise correlation inside equity_bear months higher by less than 0.05 | holds — mean pairwise correlation 0.30 inside equity_bear months, 0.18 outside | inside 0.299, outside 0.185, diff 0.114, days_inside 49 |
| `roots_fall_together_in_dollar_rally` | failure:dollar_rally | A dollar rally pushes dollar-priced commodities together whatever the hedging | pairwise correlation inside dollar_rally months higher by 0 or less | undecided — mean pairwise correlation 0.20 inside dollar_rally months, 0.19 outside | inside 0.198, outside 0.19, diff 0.008, days_inside 514 |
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
