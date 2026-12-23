<!-- research-pack fingerprint: c99745316781c9ca spec: f2314dd5bfc8 clock: 2025-04-24 -->
# tsmom_12_1_track_a — quick screen: **FAIL**

Ideas IDEA-037 · family `ts_momentum` · research clock 2025-04-24 · recorded by `backfill-replay` · fingerprint `c99745316781c9ca`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Time-series momentum on the Track A ETF lake: the 12-1 total return over its 63-day realised vol, per ETF (Moskowitz, Ooi & Pedersen 2012). Continuous score, monthly horizon and rebalance.

## Thesis

<!-- thesis: af2601751f38 -->

**Economic rationale.** Investors under-react to slow news and herd late, and mandate-driven hedgers let moves persist; the sign of the 12-1 month return, sized by volatility, follows those moves across the asset classes.

**What it earns — Risk premium.** Trend is short reversals: it pays an insurance-like premium in whipsaw markets and is paid in persistent moves, which gives its convex, crisis-friendly payoff.

**When it fails.**

- A sharp rebound after a bear market (a momentum crash) — proxy `bear_rebound`
- A crash shorter than the lookback — proxy `vol_spike`
- Choppy, trendless markets — not measured: no trend-strength proxy that does not reuse the signal itself

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `tsmom_12_1` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, DBO, CPER, DBA, GSG |
| inputs | etf_bars: SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, DBO, CPER, DBA, GSG; fred: DTB3 |
| n_trials (declared) | 1 |
| sample | 2006-01-03 → 2025-04-24 (18 instruments) |
| spec hash | `f2314dd5bfc8` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `ts_momentum`) | 0.060 | ≤ 0.067 | yes |
| beats every baseline | failed: equal_weight, inverse_vol | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.037 | 1.55 | 0.060 | 1.28 | 57.53% | 4836 |

Incremental ic after removing the baselines: -0.023 (t -0.88). Joint spanning α of the signal book vs the baselines: 0.28% per year, t 0.55.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.009 | 1.48 | 1.52 |
| 5d | 0.021 | 1.67 | 1.38 |
| 21d | 0.037 | 1.55 | 1.28 |
| 63d | 0.045 | 1.38 | 0.87 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.091 | 0.46 | no |
| inverse_vol | 0.065 | 0.38 | no |
| momentum_12_1 | 0.030 | 0.88 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.050 | 1.36 | 2418 |
| second_half | 0.024 | 0.79 | 2418 |
| high_vol | 0.022 | 0.62 | 2306 |
| low_vol | 0.051 | 1.69 | 2530 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 1.52% | 9.14% | 0.17 |
| equal_weight_long | 4.06% | 10.20% | 0.40 |
| long_flat (net) | 2.26% | 10.38% | 0.22 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.09；equal_weight ×0.98；long_flat ×0.96。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_momentum_12_1](report_assets/feature_momentum_12_1.png)

![feature_realized_vol](report_assets/feature_realized_vol.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/tsmom_12_1_track_a/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/tsmom_12_1_track_a/signal.yaml
```
