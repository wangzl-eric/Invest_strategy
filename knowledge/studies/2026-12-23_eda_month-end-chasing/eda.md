# EDA — IDEA-114 month-end-chasing

*2026-12-23 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

Whose money this earns and why it lasts: the card's thesis, corrected by what the data showed.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** dip_15_16 (trace), completed_against_running (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `fund_share` | who | fund clients became large holders within the sample | already known from a published table; it fixes the halves and decides nothing | holds — published (French 2008, Table I), not computed here | share_1980 0.046, share_1982 0.05, share_2000 0.244 |
| `overlap_with_month` | pressure | the groups of days see the completed month to different degrees (calendar only) | more than 0.8 of the mid-month window in the completed month: the groups do not differ, no look is run | holds — sessions counted from the dates; no fund flow is read, so the pressure itself is untested | month_end 0.977, k15_16 0.738, mid 0.477 |
| `equal_ruler` | trace | the past 21 sessions are equally spread out at month-end and in mid-month | standard deviations more than 25% apart: the rank version is then the statistic | holds | sd_month_end 0.0359, sd_mid 0.0364, gap 0.0138, skew_month_end -0.2, skew_mid -0.698, largest_month_end [0.1702, 0.1425, 0.1385, 0.135, 0.1167, 0.1127, 0.1114, 0.1082, 0.1074, 0.1001], largest_mid [0.2396, 0.2084, 0.2074, 0.2024, 0.2017, 0.1452, 0.143, 0.139, 0.133, 0.1319] |
| `month_end_against_mid` (P7) | returns | carry-over is stronger read at month-end than in mid-month (P7-1) | difference zero or negative | undecided | b_end 0.0399, b_mid 0.0304, diff 0.00945, t 0.149 |
| `dip_15_16` (P7) | trace | with 15 and 16 sessions left the slope is above zero, about 0.6 of the month-end one (P7-1) | zero or negative, as IDEA-070's dip | **refuted** — zero or below, not clearly: the story's curve is not there | b -0.0106, t -0.186, n 908 |
| `completed_against_running` (P7) | trace | the completed month matters, the running month less (P7-2) | the running month's slope at least as large | **refuted** — no support from the second look | completed -0.0244, running 0.124, t_diff -2.25, first4_share 1.46 |
| `flow_data` (P7) | failure:not measurable (clients stop acting by the month) | fund clients pay, so the difference is larger in 1982-2000 than in 1963-1981 (inside P7-1) | clearly stronger in 1963-1981 (gap between the halves at t -1.65 or lower): the payer named is wrong | undecided — no daily fund flows in the lake; the halves are the only trace and do not identify the payer | early -0.0114, t_early -0.121, late 0.0329, t_late 0.377, late_minus_early 0.0443, t_gap 0.344 |
| `loser_rebound` (P7) | failure:bear_rebound | the worst next months do not gather after winning months (inside P7-1) | more of the ten worst follow a winning month than winning months occur | holds — 1974-12-31, 1973-06-29, 1980-02-29, 1978-09-29, 2000-03-31, 1999-03-31, 1987-09-30, 1973-12-31, 1973-08-31, 1970-08-31 | after_winning 6, winning_share 0.601 |
| `restless_factor` (P7) | failure:high_vol | carry-over is weaker when the factor itself is wild (inside P7-1) | nothing: it sizes the failure | undecided — a size only, nothing refutes or confirms it; the factor's own 63-session volatility, top fifth of month-ends; not the VIX | wild -0.0857, t_wild -1.36, calm 0.17, t_calm 2.23, n_wild 90 |
| `after_publication` | failure:post_2021 | known and traded, the effect fades | cannot be seen here: nothing after 2000 is read | undecided — outside the window, not read |  |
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
