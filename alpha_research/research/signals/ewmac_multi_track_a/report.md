<!-- research-pack fingerprint: 41cf5d1722067b3e spec: 95a8b25d070c clock: 2025-04-24 -->
# ewmac_multi_track_a — quick screen: **FAIL**

Ideas IDEA-037 · family `ts_momentum` · research clock 2025-04-24 · recorded by `backfill-replay` · fingerprint `41cf5d1722067b3e`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Carver multi-speed EWMAC (EMA fast vs 4x fast, fast = 8/16/32/64) over price vol, published forecast scalars, capped +-20, equal-weight across speeds, /10. Continuous trend forecast per ETF; monthly horizon and rebalance (Track A construction is monthly).

## Thesis

<!-- thesis: 200f54ad478f -->

**Economic rationale.** Investors under-react to slow news and herd late, and mandate-driven hedgers let moves persist; a multi-speed moving-average crossover follows those persistent moves in each ETF.

**What it earns — Risk premium.** Trend is short reversals: it pays an insurance-like premium in whipsaw markets and is paid in persistent moves, which gives its convex, crisis-friendly payoff.

**When it fails.**

- A sharp rebound after a bear market (a momentum crash) — proxy `bear_rebound`
- A crash shorter than the lookback — proxy `vol_spike`
- Choppy, trendless markets — not measured: no trend-strength proxy that does not reuse the signal itself

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `ewmac_multi` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG |
| inputs | etf_bars: SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG; fred: DTB3 |
| n_trials (declared) | 1 |
| sample | 2005-02-24 → 2025-04-24 (18 instruments) |
| spec hash | `95a8b25d070c` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `ts_momentum`) | 0.033 | ≤ 0.067 | yes |
| beats every baseline | failed: equal_weight, inverse_vol | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.053 | 2.14 | 0.016 | 1.89 | 57.70% | 5052 |

Incremental ic after removing the baselines: 0.013 (t 0.39). Joint spanning α of the signal book vs the baselines: 2.16% per year, t 1.20.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.011 | 1.43 | 1.42 |
| 5d | 0.026 | 1.94 | 1.79 |
| 21d | 0.053 | 2.14 | 1.89 |
| 63d | 0.087 | 2.17 | 2.38 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.088 | 1.29 | no |
| inverse_vol | 0.062 | 1.21 | no |
| momentum_12_1 | 0.029 | 0.80 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.076 | 1.96 | 2526 |
| second_half | 0.031 | 0.98 | 2526 |
| high_vol | 0.067 | 1.41 | 2343 |
| low_vol | 0.042 | 2.11 | 2709 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 2.06% | 9.98% | 0.21 |
| equal_weight_long | 4.25% | 10.45% | 0.41 |
| long_flat (net) | 3.60% | 10.30% | 0.35 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.00；equal_weight ×0.96；long_flat ×0.97。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_ewmac_8](report_assets/feature_ewmac_8.png)

![feature_ewmac_16](report_assets/feature_ewmac_16.png)

![feature_ewmac_32](report_assets/feature_ewmac_32.png)

![feature_ewmac_64](report_assets/feature_ewmac_64.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/ewmac_multi_track_a/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/ewmac_multi_track_a/signal.yaml
```
