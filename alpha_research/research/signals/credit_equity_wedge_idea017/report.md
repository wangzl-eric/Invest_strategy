<!-- research-pack fingerprint: a8280503e100e6b9 spec: 6b4613fc0728 clock: 2025-03-25 -->
# credit_equity_wedge_idea017 — quick screen: **FAIL**

Ideas IDEA-017 · family `value` · research clock 2025-03-25 · recorded by `screen` · fingerprint `a8280503e100e6b9`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Credit-vs-equity valuation wedge: (1 - 10y percentile of the Baa-10y spread) minus the 10y percentile of nonfinancial corporate equity market value / GDP; +w on SPY, -w on HYG and LQD, ranked across the three. Quarterly horizon, monthly rebalance.

## Thesis

<!-- thesis: 5e9b51ebae14 -->

**Economic rationale.** Credit's marginal buyers (insurers, pensions, ratings-bucketed and index funds) must own credit whatever the spread and cannot substitute equity, so reach-for-yield compresses spreads without compressing equity multiples; when credit is rich against its history and equity is not, equity pays more per unit of the same firms' risk over the next quarter.

**What it earns — Mispricing.** Credit is overpriced relative to equity by mandate-constrained buyers when spreads sit rich against their own history while equity valuations do not; the wedge closes as spreads normalise, and it persists because the constraint is regulatory and mandate-based, not informational.

**When it fails.**

- A recession hits equity harder than credit — proxy `equity_bear`
- Central-bank credit buying holds spreads tight for longer — proxy `qe_expanding`
- Equity multiples are themselves stretched, so neither claim is cheap — not measured: no regimes.py proxy for equity valuation; the signal's own input would be circular

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `credit_equity_wedge` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 63d / 21d |
| universe | SPY, HYG, LQD |
| inputs | etf_bars: SPY, HYG, LQD; fred: BAA10Y, NCBEILQ027S, GDP, DTB3 |
| n_trials (declared) | 16 |
| sample | 2003-09-18 → 2025-03-25 (3 instruments) |
| spec hash | `6b4613fc0728` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `value`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.104 | -1.60 | 0.945 | -0.66 | 37.13% | 4455 |

Note, 2026-12-27: the minus sign is not a calculation error, and it does not mean the rule works the other way round (t -1.60, no different from chance). SPY beat the average of the two credit funds over the next quarter on 66.8% of the days the rule preferred shares and on 66.7% of the days it preferred credit, so the rule separated nothing. The number is negative because the rule preferred credit on 69% of the days while shares mostly won.

Incremental rank_ic after removing the baselines: — (t —). Joint spanning α of the signal book vs the baselines: 0.83% per year, t 0.96.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.002 | -0.16 | -0.16 |
| 5d | -0.025 | -1.25 | 0.04 |
| 21d | -0.059 | -1.50 | -2.16 |
| 63d | -0.104 | -1.60 | -0.66 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | -0.279 | 1.08 | yes |
| momentum_12_1 | 0.144 | -0.24 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.116 | -1.21 | 2228 |
| second_half | -0.092 | -1.05 | 2227 |
| high_vol | -0.134 | -1.11 | 1160 |
| low_vol | -0.094 | -1.28 | 3295 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -0.16% | 6.40% | -0.02 |
| equal_weight_long | 3.86% | 7.91% | 0.49 |
| top_1 (net) | 3.47% | 6.85% | 0.51 |
| top_minus_ew_net | -0.39% | 8.26% | -0.05 |

Correction, 2026-12-24: the rows above count the days before the first trade (2003-10-03; 33% of the sample) as days with zero return, which makes returns and volatility too small. From the first trade: equal_weight_long 5.79% a year, volatility 9.68%, Sharpe 0.60; signal -0.24%, 7.83%, -0.03. top_1 first trades on 2004-02-04 and from then earns 5.28%, 8.45%, 0.63. The gates do not use this table, so the verdict is unchanged.

Correction, 2026-12-27: top_1 was booked wrong. HYG and LQD always have the same score; when they tied for the one place the book bought neither, and it stood empty on 155 of 258 rebalance dates. With half of the place for each, top_1 earns 4.44%, 8.92%, 0.50 in this table and top_minus_ew_net 0.58%, 5.60%, 0.10; from 2004-02-04, the first day with a return in the old booking, top_1 earns 6.67%, 10.99%, 0.61 (the repaired book buys half in LQD at the open of 2003-10-02; its first day with a return is 2003-10-03). HYG has no price before 2007-04-12, so until then its half earned nothing; from that day, when both funds trade, top_1 earns 6.42%, 11.29%, 0.57, and with the old booking 4.83%, 8.34%, 0.58. The run, its files and the picture below are as recorded. No gate reads this book, so the FAIL is unchanged. Corrected days: `knowledge/studies/2026-12-24_what_gets_in/correct_017.py`.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.56；equal_weight ×1.26；top_1 ×1.46。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_credit_spread](report_assets/feature_credit_spread.png)

![feature_equity_valuation](report_assets/feature_equity_valuation.png)

![feature_wedge](report_assets/feature_wedge.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/credit_equity_wedge_idea017/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/credit_equity_wedge_idea017/signal.yaml
```
