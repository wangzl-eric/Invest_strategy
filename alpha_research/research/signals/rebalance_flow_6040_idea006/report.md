<!-- research-pack fingerprint: 487d91c5a8fbc029 spec: aabd065043f8 clock: 2025-03-25 -->
# rebalance_flow_6040_idea006 — quick screen: **FAIL**

Ideas IDEA-006 · family `flow_positioning` · research clock 2025-03-25 · recorded by `backfill-replay` · fingerprint `487d91c5a8fbc029`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Month-end rebalancing flow of a 60/40 calendar mandate (IDEA-006): the month-to-date equity overweight of a SPY/IEF book reset at the previous month-end close, scored only in the last 5 weekdays of the month — SPY scores -drift, TLT +drift. Next-day horizon, daily rebalance.

## Thesis

<!-- thesis: 757d16f79732 -->

**Economic rationale.** A 60/40 calendar mandate must sell the leg that rose and buy the one that fell at month end, regardless of view, so the month-to-date drift forecasts the direction of next week's forced flow.

**What it earns — Risk premium.** A liquidity-provision premium: you take the other side of forced rebalancing and are paid for warehousing the leg that has just fallen until the mandated flow arrives.

**When it fails.**

- Momentum and vol-targeting flows outweigh rebalancing in a persistent sell-off — proxy `equity_drawdown`
- A volatility shock delays rebalancing or makes owners widen their bands — proxy `vol_spike`
- The flow is front-run, so prices move before the rebalancing window — not measured: front-running and band changes are not observable in our data

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `rebalance_flow_6040` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 1d / 1d |
| universe | SPY, TLT |
| inputs | etf_bars: SPY, IEF, TLT; fred: DTB3 |
| n_trials (declared) | 6 |
| sample | 2002-09-24 → 2025-03-25 (2 instruments) |
| spec hash | `aabd065043f8` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `flow_positioning`) | 0.495 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | 0.4 days | ≥ 1 days | no |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.052 | 1.39 | 0.082 | 1.40 | 49.61% | 1284 |

Incremental ic after removing the baselines: 0.051 (t 1.29). Joint spanning α of the signal book vs the baselines: -1.10% per year, t -0.92.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.052 | 1.39 | 1.40 |
| 5d | -0.041 | -0.90 | 0.02 |
| 21d | -0.051 | -0.68 | -0.93 |
| 63d | -0.055 | -0.79 | -1.81 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.027 | -1.00 | no |
| inverse_vol | 0.024 | -0.89 | no |
| momentum_12_1 | 0.008 | -0.69 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.099 | 1.44 | 642 |
| second_half | 0.006 | 0.18 | 642 |
| high_vol | 0.072 | 1.01 | 623 |
| low_vol | 0.033 | 1.19 | 661 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -0.72% | 5.96% | -0.12 |
| equal_weight_long | 2.24% | 4.31% | 0.52 |
| long_flat (net) | 2.71% | 8.14% | 0.33 |

Correction, 2026-12-24: equal_weight_long in this table is held only on the days the signal has a score, 27% of the sample. The same funds held at equal weight all the time earn 7.14% a year at 9.54% volatility, Sharpe 0.75. The gates do not use either row, so the verdict is unchanged.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.68；equal_weight ×2.32；long_flat ×1.23。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_month_to_date_drift](report_assets/feature_month_to_date_drift.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/rebalance_flow_6040_idea006/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/rebalance_flow_6040_idea006/signal.yaml
```
