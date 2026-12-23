<!-- research-pack fingerprint: 54735966faf5027b spec: 8ac04a8d79cb clock: 2025-04-24 -->
# breakout_multi_track_a — quick screen: **FAIL**

Ideas IDEA-037 · family `ts_momentum` · research clock 2025-04-24 · recorded by `backfill-replay` · fingerprint `54735966faf5027b`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Carver multi-speed breakout: position of price in its N-day high-low range (N = 20/40/80/160/320), smoothed with span N/4, published scalars, capped +-20, equal-weight, /10. Continuous trend forecast per ETF; monthly horizon and rebalance.

## Thesis

<!-- thesis: e3adc518a4b5 -->

**Economic rationale.** Prices that break out of their recent range keep moving because investors under-react to slow news and herd late, and mandate-driven hedgers let moves persist; a multi-speed breakout forecast follows those moves in each ETF.

**What it earns — Risk premium.** Trend is short reversals: it pays an insurance-like premium in whipsaw markets and is paid in persistent moves, which gives its convex, crisis-friendly payoff.

**When it fails.**

- A sharp rebound after a bear market (a momentum crash) — proxy `bear_rebound`
- A crash shorter than the lookback — proxy `vol_spike`
- Choppy, trendless markets — not measured: no trend-strength proxy that does not reuse the signal itself

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `breakout_multi` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG |
| inputs | etf_bars: SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG; fred: DTB3 |
| n_trials (declared) | 1 |
| sample | 2005-01-31 → 2025-04-24 (18 instruments) |
| spec hash | `8ac04a8d79cb` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `ts_momentum`) | 0.018 | ≤ 0.067 | yes |
| beats every baseline | failed: equal_weight, inverse_vol | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.060 | 2.52 | 0.006 | 1.96 | 58.65% | 5069 |

Incremental ic after removing the baselines: 0.026 (t 0.87). Joint spanning α of the signal book vs the baselines: 2.41% per year, t 1.26.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.014 | 1.90 | 1.88 |
| 5d | 0.033 | 2.53 | 2.04 |
| 21d | 0.060 | 2.52 | 1.96 |
| 63d | 0.101 | 2.64 | 3.10 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.088 | 1.35 | no |
| inverse_vol | 0.062 | 1.28 | no |
| momentum_12_1 | 0.029 | 0.99 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.079 | 2.18 | 2535 |
| second_half | 0.040 | 1.33 | 2534 |
| high_vol | 0.088 | 2.01 | 2343 |
| low_vol | 0.035 | 1.74 | 2726 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 2.41% | 10.09% | 0.24 |
| equal_weight_long | 4.33% | 10.46% | 0.41 |
| long_flat (net) | 3.79% | 10.42% | 0.36 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×0.99；equal_weight ×0.96；long_flat ×0.96。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_breakout_20](report_assets/feature_breakout_20.png)

![feature_breakout_40](report_assets/feature_breakout_40.png)

![feature_breakout_80](report_assets/feature_breakout_80.png)

![feature_breakout_160](report_assets/feature_breakout_160.png)

![feature_breakout_320](report_assets/feature_breakout_320.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/breakout_multi_track_a/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/breakout_multi_track_a/signal.yaml
```
