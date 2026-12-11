# EDA — IDEA-058 EDA: skewness premium within asset class on the futures roots (IDEA-058, futures form)

*2026-12-12 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** small_traders_hold_positive_skew (who).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `small_traders_hold_positive_skew` | who | If lottery buyers are behind it, small traders hold more of the positively skewed commodities | the median month-end Spearman across the 10 commodities of skewness with small traders' net long / open interest is 0 or below | **refuted** — median -0.273 (t -2.89); non-commercials -0.382 | small_traders {'median': -0.273, 'mean': -0.241, 't_nw12': -2.89, 'share_above_0': 0.231, 'months': 173, 'median_share_by_root': {'GC': 0.046, 'SI': 0.082, 'HG': 0.006, 'PL': 0.072, 'PA': 0.018, 'CL': 0.01, 'NG': 0.024, 'ZC': -0.035, 'ZS': -0.038, 'ZW': -0.021}}, non_commercials {'median': -0.382, 'mean': -0.329, 't_nw12': -4.82, 'share_above_0': 0.156, 'months': 173, 'median_share_by_root': {'GC': 0.352, 'SI': 0.196, 'HG': 0.02, 'PL': 0.343, 'PA': 0.325, 'CL': 0.176, 'NG': -0.088, 'ZC': 0.093, 'ZS': 0.102, 'ZW': -0.062}} |
| `oi_grows_after_up_jumps` | pressure | Buyers pile in after an upside jump: open interest grows more after up-jumps than after down-jumps | mean abnormal 5-session open-interest growth after up-jumps minus after down-jumps is 0 or below | holds — +1.45 pp (Welch t 2.72); 788 up-jumps, 946 down-jumps | diff_pp 1.45, welch_t 2.72, mean_up_pp -2.27, mean_down_pp -3.72, n_up 788, n_down 946, by_class {'commodity': {'diff_pp': 0.57, 'n_up': 419, 'n_down': 455}, 'equity': {'diff_pp': 2.55, 'n_up': 99, 'n_down': 198}, 'rates': {'diff_pp': -0.44, 'n_up': 122, 'n_down': 113}, 'fx': {'diff_pp': 3.52, 'n_up': 148, 'n_down': 180}} |
| `skew_is_a_lasting_trait` | trace | Skew is a lasting trait of each future, so buyers can see and pay for it | the mean 12-month within-class rank autocorrelation (non-overlapping windows) is 0.1 or below | undecided — 12-month +0.196 (t 5.54); 1-month +0.853 | by_lag {1: {'mean': 0.853, 't_nw': 74.97, 'pairs': 172}, 3: {'mean': 0.67, 't_nw': 28.69, 'pairs': 170}, 6: {'mean': 0.484, 't_nw': 15.82, 'pairs': 167}, 12: {'mean': 0.196, 't_nw': 5.54, 'pairs': 161}, 24: {'mean': 0.061, 't_nw': 1.69, 'pairs': 149}} |
| `skew_not_carry_or_momentum` | trace | The score is skew, not carry, momentum or volatility under another name (P8, P6) | any median within-class rank correlation with carry, momentum or volatility is 0.5 or more in absolute value, or the median residual share 1-R^2 is under 0.4 | holds — carry +0.24, momentum +0.01, volatility +0.13; residual share 0.84 | rank_corr {'carry': {'median': 0.236, 'mean': 0.235, 'months': 173}, 'momentum_12m': {'median': 0.015, 'mean': 0.022, 'months': 173}, 'vol_252': {'median': 0.128, 'mean': 0.132, 'months': 173}}, residual_share_median 0.842, r2_months 173 |
| `within_class_bets` | returns | The 38 roots hold enough separate bets inside their classes for a rank to work | weekly within-class bets (G56's count, 2010-07 to 2021-12) are under 5 | holds — 14.35 weekly within-class bets; B_eq 9.66 -> equity12, power at IC 0.015 = 0.059 | bets 14.3, weeks 601, first 2010-07-07, last 2022-01-05, power {'bets_within_class': 14.35, 'months_T_w': 173, 'table_periods': 257, 'bets_equivalent': 9.66, 'table': 'equity12', 'below_smallest': False, 'gate_rules': 3, 'n_trials': 4, 'power_ic_0.01': 0.043, 'method': 'UP-29 rule set 3 screen table, equity12, cross_sectional: power_n7 at IC 0.03 = 0.175 (linear between studied ICs)', 'power_ic_0.015': 0.059, 'power_ic_0.02': 0.075, 'power_ic_0.03': 0.175} |
| `p7_within_class_ic` (P7) | returns | Inside each class, the most negatively skewed futures earn more over the next month (P7-1) | mean rank IC <= 0 | holds — mean rank IC +0.0371 (t 2.97, 127 month-ends), train to 2021-12-31 | ic_mean 0.0371, t 2.97, n 127, p_value 0.0015, bh_adjusted_p 0.003, n_family_specs 2, research_clock 2021-12-31, ledger_id 49 |
| `p7_beyond_carry_momentum` (P7) | returns | Part of it is not in carry or momentum, so it adds to the base book (P7-2) | mean rank IC <= 0 | holds — mean rank IC +0.0261 (t 1.32, 127 month-ends), train to 2021-12-31 | ic_mean 0.0261, t 1.32, n 127, p_value 0.0932, bh_adjusted_p 0.14, n_family_specs 3, research_clock 2021-12-31, ledger_id 50, half_of_p7_1 0.0186 |
| `p7_commodities` (P7) | returns | Among commodities alone, where the published evidence is strongest, the most negatively skewed earn more (P7-3) | mean rank IC <= 0 | holds — mean rank IC +0.0409 (t 1.71, 127 month-ends), train to 2021-12-31 | ic_mean 0.0409, t 1.71, n 127, p_value 0.0439, bh_adjusted_p 0.0879, n_family_specs 4, research_clock 2021-12-31, ledger_id 51 |
| `negative_skew_is_crash_exposure` | failure:equity_bear | The negatively skewed futures are the ones that fall with an equity crash, so the long side loses together in a bear market (P3) | the median month-end within-class Spearman of skewness with tail beta to ES is 0 or above | undecided — median -0.089 over 173 month-ends | median -0.089, mean -0.095, share_below_0 0.607, months 173, median_tail_beta_by_class {'commodity': 0.2, 'equity': 0.987, 'fx': 0.121, 'rates': -0.065}, rank_autocorr_1m {'equity_bear_months': 0.469, 'other_months': 0.858, 'months_inside': 2} |
| `one_day_sets_the_skew` | failure:vol_spike | In a volatility shock one day sets the trailing skew, so the ranking is noise | the largest-day share, months with a vol_spike day over others, is under 1.1 and the 1-month within-class rank autocorrelation is not lower in those months | undecided — share ratio 1.05; persistence 0.84 inside vs 0.86 outside | share_ratio 1.05, share_inside 0.124, share_outside 0.118, share_median_all 0.116, months_inside 61, rank_autocorr_1m_inside 0.845, rank_autocorr_1m_outside 0.858, difference -0.013 |
| `dispersion_after_2021` | failure:post_2021 | After publication the effect is traded away: the within-class spread of skew or its persistence falls | the within-class IQR ratio, post_2021 over earlier months, is 1 or more and the later 12-month persistence is not lower | holds — IQR ratio 0.98; 12-month persistence 0.27 after vs 0.16 before | iqr_ratio_median_over_classes 0.98, iqr_ratio_by_class {'commodity': 1.206, 'equity': 0.879, 'rates': 0.888, 'fx': 1.071}, rank_autocorr_12m_after 0.269, rank_autocorr_12m_before 0.156, months_post 57, pairs_after 57 |
| `not_a_fixed_ordering` | failure:static_allocation | The within-class ranking is not a fixed ordering, so a return would not be a static allocation (thesis condition 4, checked on the signal alone) | each root's own mean rank explains 50% or more of the variance of the month-end within-class rank | holds — fixed per-root share 0.17; commodity sectors 0.11 | fixed_root_share 0.168, by_class {'commodity': 0.198, 'equity': 0.039, 'fx': 0.16, 'rates': 0.222}, commodity_sector_share 0.106, root_months 6574 |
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
