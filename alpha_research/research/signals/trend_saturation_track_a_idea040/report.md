<!-- research-pack fingerprint: 7822988085743eb8 spec: 7287dfd45279 clock: 2025-05-06 -->
# trend_saturation_track_a_idea040 — quick screen: **FAIL**

Ideas IDEA-040 · family `flow_positioning` · research clock 2025-05-06 · recorded by `backfill-replay` · fingerprint `7822988085743eb8`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Minus the location of the Carver EWMAC trend replica inside its own trailing 252-session high-low range, rescaled to [-1, 1], per ETF. A saturated long replica scores -1 (trim), a saturated short +1. Monthly horizon and rebalance.

## Thesis

<!-- thesis: d0e3463b0109 -->

**Economic rationale.** A rule-based cohort at its risk-budget bound cannot add, so its forward flow becomes one-sided; when that asymmetry disappears, the crowded state has normalised.

**What it earns — Risk premium.** A liquidity-provision premium against mandate-truncated flow: trimming with the cohort's one-sided flow and supplying liquidity into its squeezes.

**When it fails.**

- A volatility shock de-levers the whole cohort at once — proxy `vol_spike`
- A persistent trend keeps the cohort saturated for months — not measured: no trend-persistence proxy independent of the signal
- The replicated position drifts from what trend followers actually hold — not measured: no trend-follower holdings in the lake

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `trend_saturation` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG |
| inputs | etf_bars: SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG; fred: DTB3 |
| n_trials (declared) | 8 |
| sample | 2006-02-23 → 2025-05-06 (18 instruments) |
| spec hash | `7287dfd45279` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `flow_positioning`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.044 | -1.63 | 0.949 | -1.70 | 44.21% | 4809 |

Incremental ic after removing the baselines: -0.003 (t -0.10). Joint spanning α of the signal book vs the baselines: -3.04% per year, t -1.54.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.010 | -1.14 | -1.11 |
| 5d | -0.022 | -1.45 | -1.10 |
| 21d | -0.044 | -1.63 | -1.70 |
| 63d | -0.066 | -1.45 | -2.09 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.087 | -1.70 | no |
| inverse_vol | 0.062 | -1.61 | no |
| momentum_12_1 | 0.029 | -0.96 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.056 | -1.34 | 2405 |
| second_half | -0.032 | -0.94 | 2404 |
| high_vol | -0.058 | -1.15 | 2343 |
| low_vol | -0.031 | -1.58 | 2466 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -2.36% | 10.30% | -0.23 |
| equal_weight_long | 3.93% | 10.36% | 0.38 |
| long_flat (net) | 4.60% | 14.82% | 0.31 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×0.97；equal_weight ×0.97；long_flat ×0.67。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_trend_position](report_assets/feature_trend_position.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/trend_saturation_track_a_idea040/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/trend_saturation_track_a_idea040/signal.yaml
```
