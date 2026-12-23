<!-- research-pack fingerprint: bb3558463ed26b34 spec: 7b57ae7e7e19 clock: 2025-04-28 -->
# duration_carry_xs_idea049 — quick screen: **FAIL**

Ideas IDEA-049 · family `rates_curve` · research clock 2025-04-28 · recorded by `backfill-replay` · fingerprint `bb3558463ed26b34`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Duration carry + roll-down per unit of duration on the US Treasury ETF ladder, from the FRED constant-maturity curve (PIT, linear interpolation): (y(M) - y(3m) + D (y(M) - y(M-1))) / D. Cross-section: rank the five buckets by carry per unit of duration each day.

## Thesis

<!-- thesis: 9e7ebc95f555 -->

**Economic rationale.** If the term premium is compensation for duration risk, the bucket offering the most carry plus roll-down per unit of duration should earn the most per unit of rate risk across the ladder.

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
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SHY, IEI, IEF, TLT, ZROZ |
| inputs | etf_bars: SHY, IEI, IEF, TLT, ZROZ; fred: DTB3, DGS2, DGS5, DGS10, DGS30 |
| n_trials (declared) | 5 |
| sample | 2003-01-03 → 2025-04-28 (5 instruments) |
| spec hash | `7b57ae7e7e19` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `rates_curve`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.064 | -1.76 | 0.961 | -1.19 | 46.08% | 5593 |

Incremental rank_ic after removing the baselines: 0.000 (t 0.04). Joint spanning α of the signal book vs the baselines: -1.43% per year, t -1.28.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.015 | -1.48 | -1.48 |
| 5d | -0.032 | -1.72 | -1.63 |
| 21d | -0.064 | -1.76 | -1.19 |
| 63d | -0.142 | -2.28 | -1.72 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | -0.046 | -1.06 | no |
| momentum_12_1 | -0.052 | -1.71 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.063 | -1.24 | 2797 |
| second_half | -0.065 | -1.25 | 2796 |
| high_vol | 0.012 | 0.28 | 3231 |
| low_vol | -0.169 | -2.94 | 2362 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.87% | 6.44% | -0.29 |
| equal_weight_long | 2.47% | 8.57% | 0.29 |
| top_1 (net) | 0.80% | 8.77% | 0.09 |
| top_minus_ew_net | -1.67% | 7.16% | -0.23 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.55；equal_weight ×1.17；top_1 ×1.14。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_curve](report_assets/feature_curve.png)

![feature_carry](report_assets/feature_carry.png)

![feature_rolldown](report_assets/feature_rolldown.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/duration_carry_xs_idea049/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/duration_carry_xs_idea049/signal.yaml
```
