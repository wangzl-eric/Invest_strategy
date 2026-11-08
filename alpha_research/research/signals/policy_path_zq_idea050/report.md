<!-- research-pack fingerprint: 864fd67db94664f4 spec: 5baf309c2999 clock: 2025-04-29 -->
# policy_path_zq_idea050 — quick screen: **FAIL**

Ideas IDEA-050 · family `rates_curve` · research clock 2025-04-29 · recorded by `backfill-replay` · fingerprint `864fd67db94664f4`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Minus the ZQ curve slope (annualised log change of the IMM price from the front to the furthest active month within a year; > 0 = hikes priced), broadcast to every duration ETF: long duration when the strip prices cuts, underweight when it prices hikes.

## Thesis

<!-- thesis: b4be10be7a2b -->

**Economic rationale.** Fed cycles are persistent while forecasters extrapolate mean reversion and under-forecast recessions, so the priced direction of the policy path under-predicts how far a cycle runs; when cuts are priced, duration earns more than its carry.

**What it earns — Mispricing.** An expectation error: the priced path under-predicts cycle persistence, most of all in easing cycles, and whoever hedges at priced levels loses.

**When it fails.**

- A hiking cycle, when part of a priced hike is risk premium rather than expectation — proxy `hiking_cycle`
- The zero bound, when the strip cannot price cuts — proxy `zero_rates`
- An inflation regime in which the Fed moves faster than its smoothed history — proxy `high_inflation`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `policy_path_priced_change` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 63d / 21d |
| universe | SHY, IEI, IEF, TLT, ZROZ |
| inputs | etf_bars: SHY, IEI, IEF, TLT, ZROZ; fred: DTB3; futures_curve: ZQ |
| n_trials (declared) | 5 |
| sample | 2010-06-07 → 2025-04-29 (5 instruments) |
| spec hash | `5baf309c2999` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `rates_curve`) | 0.704 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.069 | 0.58 | 0.282 | 0.51 | 44.25% | 3684 |

Incremental ic after removing the baselines: 0.013 (t 0.12). Joint spanning α of the signal book vs the baselines: -0.45% per year, t -0.21.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.017 | 0.85 | 0.86 |
| 5d | 0.035 | 0.92 | 0.83 |
| 21d | 0.067 | 0.84 | 0.66 |
| 63d | 0.069 | 0.58 | 0.51 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.091 | -0.34 | no |
| inverse_vol | 0.095 | -0.45 | no |
| momentum_12_1 | 0.136 | -0.50 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.110 | -2.73 | 1842 |
| second_half | 0.248 | 1.08 | 1842 |
| high_vol | 0.186 | 0.66 | 1472 |
| low_vol | -0.009 | -0.16 | 2212 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.16% | 9.34% | -0.12 |
| equal_weight_long | 1.57% | 9.35% | 0.17 |
| long_flat (net) | 0.35% | 5.80% | 0.06 |

![cumulative](report_assets/cumulative.png)

## Signal construction

![scores](report_assets/scores.png)

![feature_priced_path_change](report_assets/feature_priced_path_change.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/policy_path_zq_idea050/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/policy_path_zq_idea050/signal.yaml
```
