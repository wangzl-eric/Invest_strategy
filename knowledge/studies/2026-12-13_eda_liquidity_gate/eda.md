# EDA — IDEA-093 gate the whole base book when everyone needs dollars at once

*2026-12-13 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** older_years_usable (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `coverage` | trace | The inputs cover the years the plan names, without gaps, and a signal sees a FRED value one day late | an input starts later than the plan says, or a row shows a FRED value of its own day | holds — a missing volume or range blanks only sign 4 of that fund | gates_judged_from 2008-06-06, first_days SPY 1993-02-01, IWM 2000-05-30, EFA 2001-08-28, EEM 2003-04-15, EWJ 1996-03-19, SHY 2002-07-31, IEF 2002-07-31, TLT 2002-07-31, TIP 2003-12-08, LQD 2002-07-31, HYG 2007-04-12, EMB 2007-12-20, GLD 2004-11-19, SLV 2006-05-01, USO 2006-04-11, DBA 2007-01-08, GSG 2006-07-24, VIXCLS 1993-01-04, VXVCLS 2007-12-04, DTWEXBGS 2006-01-02, DFF 1993-01-01, DTB3 1993-01-04, BAA10Y 1993-01-04, DFII10 2003-01-02, T10YIE 2003-01-02, DGS10 1993-01-04, WRESBAL 2002-12-18, SP500 1993-01-05, US5 1993-01-05, US10 1993-01-05, US20 1993-01-05, GOLD 1993-01-05, COPPER 1995-09-05, CRUDE_W 1993-01-05, DX 1993-01-05, seen_ret none, seen_open none, seen_high none, seen_low none, seen_volume EMB 1, unseen_ret none, unseen_open none, unseen_high none, unseen_low none, unseen_volume none, fred_longest_gap_days_seen 7, fred_longest_gap_days_unseen 7, rows_that_show_yesterdays_VIX 1, rows_equal_to_todays_VIX 0.0041 |
| `episode_counts` | returns | Squeezes are rare but there is more than one in the unseen years (plan §6: 5 to 12 seen, 1 to 4 unseen) | fewer than two in the unseen years: no final run on them can ever pass | undecided — from the unseen and the older years only these counts were read | D1_2008_2021 4, D1_days_2008_2021 30, D1_2022_2025 3, D1_1993_2007_older_label 1, D2_2008_2021 34, D2_2022_2025 12, sessions 3516 seen, 929 unseen, 3623 older |
| `more_than_bad_luck` | returns | There are more squeezes than calm markets with the same correlations and tails would show by accident | D1's count for 2008 to 2021 is at or below the mean of the simulated calm markets | undecided — correlations and tails of 2008 to 2021 were used for all three windows, because only counts may be read elsewhere | seen_counted_vs_by_accident 4 vs 3.8  (80% range 1 to 6), unseen_counted_vs_by_accident 3 vs 1.0  (80% range 0 to 2), older_counted_vs_by_accident 1 vs 2.9  (80% range 1 to 5), chance_of_at_least_the_seen_count 0.536, tail_dof 4.9 (older label 5.3) |
| `older_years_usable` | trace | The version of the five signs that can be built for 1993 to 2007 raises the same alarms as the full one | fewer than 70% of the alarms have one of the other version within ten sessions, in either direction | **refuted** — signals only, 2008 to 2021 | five_full_found_in_older 0.5, five_older_found_in_full 0.2, five_alarms_full_vs_older 4 vs 10, pair_full_found_in_older 0.5, pair_older_found_in_full 0.62, pair_alarms_full_vs_older 28 vs 21, rank_correlation_of_the_averages 0.88, squeezes_2008_2021_D1_vs_older_label 4 vs 3 |
| `power_measured` | returns | A single final run on years nobody has looked at can tell a gate that catches 40% of squeezes from luck | pass probability under 0.10 even with 1993 to 2007 added to 2022 to 2025 (stop 1 of the plan) | holds — averaged over the prior (40%, 20% to 60%); luck from alarms moved to random dates, the true overlap is not read | squeezes_2022_2025 3, squeezes_with_1993_2007 4, judged_for_the_luck_rate 4, luck_rate_pair 0.196, luck_rate_five 0.031, pass_2022_2025_planned 0.082, pass_with_older_planned 0.205, needed_planned 3 of 3; 3 of 4, pass_2022_2025_pair 0.082, pass_with_older_pair 0.041, needed_pair 3 of 3; 4 of 4, pass_2022_2025_five 0.36, pass_with_older_five 0.515, needed_five 2 of 3; 2 of 4 |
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
