# EDA — IDEA-112 insider-market-tilt

*2026-12-21 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `buyers_are_insiders` | who | The purchases are deliberate bets by officers and directors, not plan trades | under half of qualifying purchase filings have an officer or director among the owners | holds — 80% of 377,777 purchase filings (2006 to 2025-09) have an officer or director among the owners (lowest year 71%); 10b5-1 box ticked on 4.2% of the 26,021 officer and director purchase filings that answer it (2023-04 to 2025-09) | purchase_filings 377777, share_od 0.801, share_od_min_year 0.711, share_od_by_year {2006: 0.8076, 2007: 0.8072, 2008: 0.7416, 2009: 0.7777, 2010: 0.796, 2011: 0.8304, 2012: 0.8413, 2013: 0.8342, 2014: 0.8258, 2015: 0.8201, 2016: 0.8005, 2017: 0.8106, 2018: 0.711, 2019: 0.7469, 2020: 0.861, 2021: 0.8459, 2022: 0.8361, 2023: 0.8189, 2024: 0.7942, 2025: 0.8122}, plan_share_2023_04_on 0.0421, plan_reported 26021 |
| `buying_follows_falls` | pressure | Insiders as a whole buy after the market falls | positive | holds — Spearman of b with SPY's return over the 63 sessions to t -0.49, over 126 sessions -0.68 (180 month ends, 2006-12 to 2021-12) | spearman_63 -0.492, spearman_126 -0.68, n 180 |
| `not_only_price` | trace | The score carries more than the past price | Spearman with SPY's trailing 6-month return below -0.8 (the score is a price signal) | holds — Spearman of s with SPY's trailing 126-session return -0.53, with its drawdown from the 252-session high -0.38 (145 month ends, 2009-11 to 2021-12) | spearman_126 -0.531, spearman_dd -0.375, n 145 |
| `not_a_filer_count` | trace | The score moves with buying, not with the number of filers | correlation with the numerator-only score under 0.5 | holds — correlation of s with the score on the purchasing issuers alone 0.97; a linear trend explains 21% of b's variance (2006-12 to 2025-09); filing issuers a year 5,207 to 7,849 | corr_s_num 0.97, trend_share 0.212, active_min 5207, active_max 7849 |
| `sales_mirror` | trace | Sales carry the opposite view, weaker | (descriptive) | holds — Spearman of b with the sale breadth -0.70; of the sale breadth with SPY's trailing 126-session return +0.54 (180 month ends to 2021-12) | spearman_b_bS -0.699, spearman_bS_126 0.536, n 180 |
| `episodes` | failure:vol_spike | In a crash buying jumps while volatility still rises, so the tilt adds risk at the wrong time | the tilt book's largest fall in training is deeper than the constant hold's by more than a fifth | holds — episodes, tilt vs hold: E1 -19.6% vs -17.8% (m 1.08), E2 -12.0% vs -11.7% (m 1.36), E3 -22.9% vs -19.2% (m 0.99), E4 -26.4% vs -33.4% (m 0.79); largest monthly-book fall in training -19.8% vs -24.0% (deeper by more than a fifth: False) | E1 {'m_mean': 1.0781560087767141, 'hold_pct': -17.845513708642194, 'tilt_pct': -19.593209049828186, 'hold_trough_pct': -17.90028926882542, 'tilt_trough_pct': -19.643831911807286}, E2 {'m_mean': 1.3572132997859674, 'hold_pct': -11.746972751301975, 'tilt_pct': -11.969040740395997, 'hold_trough_pct': -12.86269839754045, 'tilt_trough_pct': -15.740751511953698}, E3 {'m_mean': 0.9902165236064973, 'hold_pct': -19.17163829168643, 'tilt_pct': -22.941207434194304, 'hold_trough_pct': -19.8146972930056, 'tilt_trough_pct': -23.499463930333285}, E4 {'m_mean': 0.7934294851980978, 'hold_pct': -33.434928705494414, 'tilt_pct': -26.39472114144141, 'hold_trough_pct': -33.7476218550211, 'tilt_trough_pct': -26.70448862198983}, max_drawdown_train {'hold_pct': -23.968896829038034, 'tilt_pct': -19.778150149434282} |
| `early_in_bears` | failure:equity_bear | Insiders buy too early in a long fall | (it sizes the failure) | undecided — the tilt's own return, net 1x, in months starting in equity_bear: 7.420696336662129%/month over 1 months, rest 0.078% over 142; mean score in the state +0.69 | in {'months': 1, 'mean_month_pct': 7.420696336662129, 'sum_pct': 7.420696336662129}, out {'months': 142, 'mean_month_pct': 0.07773453570885654, 'sum_pct': 11.03830407065763}, mean_s_in 0.686 |
| `easy_money` | failure:qe_expanding | When easy money lifts everything, insiders' caution says nothing | (it sizes the failure) | undecided — the tilt's own return, net 1x, in qe_expanding months 0.114%/month over 63, rest 0.141% over 80 | in {'months': 63, 'mean_month_pct': 0.11383805849171943, 'sum_pct': 7.1717976849783245}, out {'months': 80, 'mean_month_pct': 0.14109003402926787, 'sum_pct': 11.28720272234143} |
| `measure_drift` | failure:post_2021 | The forms change what a filing holds, so the measure drifts | (descriptive) | undecided — 2022-01 to 2025-09 against 2010 to 2021: purchase filings a month 974 vs 1208; b 0.181 vs 0.202; mean score -0.37 vs -0.16 (no return read after 2021) | buy_filings_month {'pre': 1208.3819444444443, 'post': 974.4444444444445}, purchasing_issuers {'pre': 1181.201388888889, 'post': 1017.1111111111111}, filing_issuers {'pre': 5852.680555555556, 'post': 5593.355555555556}, b {'pre': 0.20168292455047931, 'post': 0.18134767710853497}, s {'pre': -0.16299690901417602, 'post': -0.36648493519007797} |
| `plan_trades` | failure:not measurable (10b5-1 before 2023) | Scheduled buying is not a view | (descriptive) | undecided — from 2023-07 month ends: 2.4% of purchasing issuers had a 10b5-1-flagged purchase; dropping them lowers b by 0.0040 on average (27 month ends) | share_flagged_issuers 0.0237, b_gap 0.00404, months 27 |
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

## 6. Economic case

Who pays and why it lasts, now that the links above were read: which of who, pressure, trace and
returns held, which did not, and whether an informed sceptic would still call the idea supported.
The sign the thesis predicts, in one line. No pass chance or power estimate (DX165).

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

<!-- One to three refined hypotheses, ranked: mechanism, what changes, who pays, data needed. Or
why none exists, and what data would change that. -->
