# EDA — IDEA-100 credit-spread-hedged

*2026-12-16 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Failure conditions not found in the data:** level_leaks_when_rising (rates_rising), book_crash_windows (book_crash_hedge).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `spread_premium_exists` | who | the hedged legs earn a premium | HC's mean <= 0 | holds — HC 2003-08-01..2021: +2.47%/yr, Sharpe 0.15, NW t 0.65 (221 months) | LQD hedged {'start': '2003-08-01', 'ann_mean': 0.0227, 'ann_vol': 0.0722, 'sharpe': 0.3149, 'nw_t_monthly': 1.68, 'months': 221}, HYG hedged {'start': '2008-05-01', 'ann_mean': 0.0657, 'ann_vol': 0.1161, 'sharpe': 0.5659, 'nw_t_monthly': 2.43, 'months': 164}, HC {'start': '2003-08-01', 'ann_mean': 0.0247, 'ann_vol': 0.1671, 'sharpe': 0.1478, 'nw_t_monthly': 0.65, 'months': 221} |
| `spread_widens_in_falls` | pressure | the premium is paid for crash risk | not negative in SPY's worst 10% months | holds — HC in SPY's worst 23 of 221 months: -5.20%/month vs +0.82% otherwise; tail beta 0.99 | worst_months 23, months 221, hc_mean_worst -0.052, hc_mean_rest 0.0082, tail_beta_on_spy_worst 0.989, spy_cut -0.0375 |
| `hedge_removes_level` | trace | the hedge takes out the level of rates | HC's |beta| on IEF > 0.4 | holds — monthly beta on IEF: LQD 0.66, HYG -0.18, HC -0.07 (SE 0.21) | LQD unhedged {'beta': 0.662, 'se': 0.089, 'months': 234}, HYG unhedged {'beta': -0.177, 'se': 0.18, 'months': 177}, HC {'beta': -0.066, 'se': 0.214, 'months': 221} |
| `hedge_ratio_path` | failure:hedge_beta_moves | HYG's rate beta moves in stress | none (a description) | holds — h_LQD 0.11..1.15 (median 0.76); h_HYG -0.99..0.42 (median -0.35) | range {'LQD': [0.108, 1.151, 0.762], 'HYG': [-0.987, 0.42, -0.354]}, windows {'2008 金融危机': {'LQD': [0.712, 0.125], 'HYG': [-0.183, -0.62]}, '2011 降级与欧债': {'LQD': [0.636, 0.626], 'HYG': [-0.272, -0.474]}, '2015-16 人民币与油价': {'LQD': [0.798, 0.842], 'HYG': [-0.155, -0.195]}, '2018 Q4': {'LQD': [0.805, 0.751], 'HYG': [-0.101, -0.145]}, '2020 新冠': {'LQD': [0.741, 0.721], 'HYG': [-0.234, -0.281]}} |
| `overlap_with_credit` | returns | HC is not just the CREDIT module again | >= 0.9 with CREDIT | holds — HC vs CREDIT daily 0.86 (monthly 0.88); vs DURATION 0.05; vs SPY 0.45 | CREDIT (M-062) {'daily': 0.856, 'monthly': 0.884, 'days': 3883}, DURATION (M-061) {'daily': 0.054, 'monthly': 0.156, 'days': 3860}, EQ {'daily': 0.534, 'monthly': 0.656, 'days': 3883}, SPY {'daily': 0.446, 'monthly': 0.576, 'days': 4638}, STRESS (M-066) {'daily': -0.669, 'monthly': -0.383, 'days': 3883} |
| `crash_both_legs` | failure:equity_drawdown | both legs lose together in crashes | HC not lower in drawdowns | holds — HC -30.8%/yr on 611 drawdown days vs +7.5% otherwise; IEF short -9.5% vs -3.6% | HC {'on_ann': -0.3077, 'off_ann': 0.0751, 'days_on': 611, 'days': 4638}, LQD {'on_ann': -0.0774, 'off_ann': 0.0704, 'days_on': 611, 'days': 4638}, HYG {'on_ann': -0.1351, 'off_ann': 0.053, 'days_on': 611, 'days': 3709}, IEF short {'on_ann': -0.0953, 'off_ann': -0.036, 'days_on': 611, 'days': 4638}, windows {'2008 金融危机': {'HC': -0.3361, 'LQD': -0.2014, 'HYG': -0.1401, 'IEF short': 0.0052}, '2011 降级与欧债': {'HC': -0.0967, 'LQD': 0.0371, 'HYG': -0.0519, 'IEF short': -0.0826}, '2015-16 人民币与油价': {'HC': -0.1468, 'LQD': 0.006, 'HYG': -0.0748, 'IEF short': -0.0866}, '2018 Q4': {'HC': -0.1867, 'LQD': -0.0528, 'HYG': -0.1102, 'IEF short': -0.0343}, '2020 新冠': {'HC': -0.46, 'LQD': -0.2088, 'HYG': -0.2553, 'IEF short': -0.0709}} |
| `etf_basis_stress` | failure:high_vol | the fund price overshoots in a run | no rebound | holds — LQD hedged -14.7% then +12.1%; HYG hedged -19.2% then +18.3% | LQD {'fall_0309_0323': -0.1469, 'rebound_0324_0430': 0.1207}, HYG {'fall_0309_0323': -0.1921, 'rebound_0324_0430': 0.1827}, HC_high_vol {'on_ann': -0.1105, 'off_ann': 0.0491, 'days_on': 709, 'days': 4638} |
| `futures_vs_etf_hedge` | failure:funding | the futures hedge gives the same module | < 0.85 | holds — daily corr 0.979 over 2640 days (2011-06..2021); Sharpe IEF-hedged 0.34, ZN-hedged 0.38 | corr 0.979, days 2640, sharpe_ief 0.341, sharpe_zn 0.384 |
| `level_leaks_when_rising` | failure:rates_rising | a correct hedge leaves no level in | gap >= 4% a year | **refuted** — HC +13.2%/yr on 462 rising-rate days vs +1.3%; gap +11.9% | on_ann 0.132, off_ann 0.0128, days_on 462, days 4638, gap 0.119 |
| `book_crash_windows` | failure:book_crash_hedge | removing duration removes the crash hedge | B no worse in 4 or more of 5 | **refuted** — B's drawdown deeper than A's in 1 of 5 windows | windows {'2008 金融危机': {'A_ret': -0.0198, 'B_ret': -0.0176, 'A_dd': -0.0208, 'B_dd': -0.0173, 'B_worse': False}, '2011 降级与欧债': {'A_ret': 0.0072, 'B_ret': -0.0002, 'A_dd': -0.0357, 'B_dd': -0.0276, 'B_worse': False}, '2015-16 人民币与油价': {'A_ret': -0.0052, 'B_ret': -0.0054, 'A_dd': -0.0086, 'B_dd': -0.006, 'B_worse': False}, '2018 Q4': {'A_ret': -0.0098, 'B_ret': -0.015, 'A_dd': -0.0125, 'B_dd': -0.017, 'B_worse': True}, '2020 新冠': {'A_ret': -0.0042, 'B_ret': -0.0235, 'A_dd': -0.0505, 'B_dd': -0.0374, 'B_worse': False}}, B_worse_count 1, of 5 |
| `book_down_months` | returns | the swapped book co-moves with stocks when stocks fall | B's down-month beta not higher | holds — down-month beta on SPY: A -0.017, B 0.013 (44 of 144 months) | A {'beta_all': 0.053, 'corr_all': 0.27, 'beta_down': -0.017, 'corr_down': -0.052, 'mean_down': -0.0019, 'down_months': 44, 'months': 144}, B {'beta_all': 0.104, 'corr_all': 0.435, 'beta_down': 0.013, 'corr_down': 0.039, 'mean_down': -0.0045, 'down_months': 44, 'months': 144} |
| `book_whole` | returns | what the swap does to the book | none (a description) | holds — 2010-2021 Sharpe A 0.56 vs B 0.67; maxDD A -5.8% vs B -4.4%; corr 0.86 | A {'2010-2021': {'excess': 0.0172, 'vol': 0.0306, 'sharpe': 0.562, 'max_dd': -0.0578, 'calmar': 0.297, 'skew': 0.092}, '2008-2021 (two runs joined)': {'excess': 0.016, 'vol': 0.0319, 'sharpe': 0.503, 'max_dd': -0.0789, 'calmar': 0.203, 'skew': 0.183}}, B {'2010-2021': {'excess': 0.0234, 'vol': 0.0348, 'sharpe': 0.673, 'max_dd': -0.0444, 'calmar': 0.527, 'skew': -0.17}, '2008-2021 (two runs joined)': {'excess': 0.0211, 'vol': 0.0349, 'sharpe': 0.607, 'max_dd': -0.0631, 'calmar': 0.335, 'skew': -0.068}}, corr_daily_A_B 0.858 |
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

## 9. Failure review

<!-- Needed before `Recommendation: close` (owner, 2026-12-13): `eda check` refuses a close without
it. Steps: .claude/skills/failure-review/SKILL.md. Delete this section for another recommendation. -->

### Where it failed

<!-- The link of the chain that broke, the number, the line it was held against. Name the one that
decided the result. -->

### Why, in the data

<!-- Case by case: what happened when it failed, when it worked, and what tells the two apart. -->

### Scope comparison

<!-- A table: the same events and costs, one row per alternative to each choice the hypothesis fixed
(what is protected, which action), the chosen one included. Or replace this heading by one line:
Scope comparison: not applicable - <why no choice was fixed by assumption>. -->

### What to add

<!-- One to three refined hypotheses, ranked: mechanism, what changes, rough prior, data needed. Or
why none exists, and what data would change that. -->
