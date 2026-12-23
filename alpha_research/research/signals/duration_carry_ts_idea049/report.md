<!-- research-pack fingerprint: 53bb2411947da812 spec: ac9aa96981da clock: 2025-04-28 -->
# duration_carry_ts_idea049 — quick screen: **PASS**

Ideas IDEA-049 · family `rates_curve` · research clock 2025-04-28 · recorded by `backfill-replay` · fingerprint `53bb2411947da812`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Duration carry + roll-down per unit of duration on the US Treasury ETF ladder, from the FRED constant-maturity curve (PIT, linear interpolation): (y(M) - y(3m) + D (y(M) - y(M-1))) / D. Time series: hold each bucket in proportion to its carry (Koijen et al. 2018 bond carry).

## Thesis

<!-- thesis: c1e5cd770d92 -->

**Economic rationale.** Holding duration bears the risk of rate rises and inflation surprises; carry plus roll-down is the part of that compensation readable off today's curve, so duration should earn more when carry per unit of duration is high.

**What it earns — Risk premium.** The term premium for bearing rate and inflation risk: borrowers who want long fixed-rate funding pay it, and price-insensitive buyers (LDI, reserve managers, the Fed under QE) accept less than fair.

**When it fails.**

- Bonds stop hedging equities and duration loses its insurance value — proxy `stock_bond_corr_positive`
- An inflation shock moves rates faster than carry can absorb — proxy `rates_rising`
- Central-bank buying pins the premium near zero — proxy `qe_expanding`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `duration_carry_rolldown` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 63d / 21d |
| universe | SHY, IEI, IEF, TLT, ZROZ |
| inputs | etf_bars: SHY, IEI, IEF, TLT, ZROZ; fred: DTB3, DGS2, DGS5, DGS10, DGS30 |
| n_trials (declared) | 5 |
| sample | 2003-01-03 → 2025-04-28 (5 instruments) |
| spec hash | `ac9aa96981da` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `rates_curve`) | 0.021 | ≤ 0.067 | yes |
| beats every baseline | failed: none | equal_weight, inverse_vol, momentum_12_1 | yes |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.223 | 2.64 | 0.004 | 2.19 | 56.71% | 5551 |

Incremental ic after removing the baselines: 0.238 (t 2.70). Joint spanning α of the signal book vs the baselines: 0.98% per year, t 1.51.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.030 | 2.38 | 2.37 |
| 5d | 0.070 | 2.88 | 2.39 |
| 21d | 0.140 | 2.80 | 2.18 |
| 63d | 0.223 | 2.64 | 2.19 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.180 | 0.82 | yes |
| inverse_vol | 0.146 | 0.64 | yes |
| momentum_12_1 | 0.176 | 1.93 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.410 | 2.85 | 2776 |
| second_half | 0.036 | 0.45 | 2775 |
| high_vol | 0.273 | 2.08 | 3189 |
| low_vol | 0.156 | 2.16 | 2362 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 1.86% | 5.70% | 0.33 |
| equal_weight_long | 2.47% | 8.57% | 0.29 |
| long_flat (net) | 3.16% | 8.68% | 0.36 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.75；equal_weight ×1.17；long_flat ×1.15。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Native replay (diagnostic, not part of the verdict)

The PASS replayed on the native event-driven engine at $50,000: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band. The account trades ETFs long-only, so the long-only book is the one it could hold; short legs would go through futures.

| | signal | long_flat |
|---|---|---|
| Sharpe, vectorized (excess) | 0.327 | 0.365 |
| Sharpe, native (excess) | 0.323 | 0.358 |
| tracking error vs vectorized (monthly, ann.) | 1.26% | 1.75% |
| orders per year | 39.1 | 12.9 |
| commission, bps of NAV per year | 2.7 | 0.9 |
| mean cash weight | 32.01% | 9.80% |
| mean short weight (not tradable in ETFs) | 15.87% | 0.00% |
| max drawdown | -18.44% | -31.85% |

![native](report_assets/native.png)

## Signal construction

![scores](report_assets/scores.png)

![feature_curve](report_assets/feature_curve.png)

![feature_carry](report_assets/feature_carry.png)

![feature_rolldown](report_assets/feature_rolldown.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/duration_carry_ts_idea049/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/duration_carry_ts_idea049/signal.yaml
```
