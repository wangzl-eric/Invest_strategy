<!-- research-pack fingerprint: 03f605db10c8b613 spec: c99db7a6f16b clock: 2025-03-25 -->
# vol_spike_idea052 — quick screen: **FAIL**

Ideas IDEA-052 · family `flow_positioning` · research clock 2025-03-25 · recorded by `screen` · fingerprint `03f605db10c8b613`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

log of VIX over its trailing 252-session median (FRED VIXCLS), the same score on SPY, IWM, EFA and EEM: positive = implied vol above its normal level, after rule-based selling. Monthly horizon, weekly rebalance.

## Thesis

<!-- thesis: 1c3cdde7e9a6 -->

**Economic rationale.** When VIX sits far above its own trailing median, rule-based sellers have cut equity exposure regardless of value, so SPY, IWM, EFA and EEM should earn more over the next month the further VIX has spiked.

**What it earns — Risk premium.** A liquidity-provision and crash-risk premium for buying from forced sellers at the worst moment, when natural liquidity providers' risk budgets shrink; the forced de-leveragers pay it.

**When it fails.**

- The spike opens a long bear market rather than a forced-flow overshoot (2008) — proxy `equity_bear`
- Policy backstops and dip-buying close the overshoot before the signal can earn it — proxy `qe_expanding`
- The spike reprices genuine credit stress rather than forced selling — not measured: the lake's credit-spread history starts in 2023

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `vol_spike` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 5d |
| universe | SPY, IWM, EFA, EEM |
| inputs | etf_bars: SPY, IWM, EFA, EEM; fred: VIXCLS, DTB3 |
| n_trials (declared) | 8 |
| sample | 2005-01-03 → 2025-03-25 (4 instruments) |
| spec hash | `c99db7a6f16b` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `flow_positioning`) | 0.447 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | 79.9 days | ≥ 5 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.076 | 1.22 | 0.112 | 1.12 | 50.72% | 5067 |

Incremental ic after removing the baselines: 0.112 (t 1.97). Joint spanning α of the signal book vs the baselines: -1.44% per year, t -0.39.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.017 | 0.70 | 0.67 |
| 5d | 0.026 | 0.60 | 0.30 |
| 21d | 0.076 | 1.22 | 1.12 |
| 63d | 0.127 | 1.28 | 0.59 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.121 | -0.53 | no |
| inverse_vol | 0.090 | -0.52 | no |
| momentum_12_1 | 0.010 | 0.55 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.012 | -0.13 | 2534 |
| second_half | 0.164 | 1.95 | 2533 |
| high_vol | 0.106 | 0.85 | 2479 |
| low_vol | 0.048 | 2.03 | 2588 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 1.76% | 19.93% | 0.09 |
| equal_weight_long | 7.89% | 19.93% | 0.40 |
| long_flat (net) | 4.86% | 17.01% | 0.29 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×0.50；equal_weight ×0.50；long_flat ×0.59。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_vix_level](report_assets/feature_vix_level.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/vol_spike_idea052/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/vol_spike_idea052/signal.yaml
```
