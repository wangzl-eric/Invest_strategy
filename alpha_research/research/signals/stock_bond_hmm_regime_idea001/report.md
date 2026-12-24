<!-- research-pack fingerprint: aa4c26696b6e794b spec: db0b9ffbc9de clock: 2025-04-26 -->
# stock_bond_hmm_regime_idea001 — quick screen: **FAIL**

Ideas IDEA-001 · family `macro_regime` · research clock 2025-04-26 · recorded by `backfill-replay` · fingerprint `aa4c26696b6e794b`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

IDEA-001 with a hidden-state estimator: a 2-state Gaussian HMM on vol-standardised SPY/TLT daily returns gives the filtered probability of the hedging (rho < 0) and co-moving (rho > 0) regimes; the score is the filtered expected correlation. Duration ETFs (TLT, IEF) score -rho, real-asset diversifiers (TIP, GLD, GSG) score +rho. Continuous score, monthly horizon and rebalance.

## Thesis

<!-- thesis: 420c5adb3afe -->

**Economic rationale.** A hidden-state model reads the growth-versus-inflation shock regime from stock and bond returns faster than a rolling window: hold duration while it hedges equities, real assets while it does not.

**What it earns — Risk premium.** The diversification premium for holding the state in which stocks and bonds fall together; as a conditioner it earns by timing that risk — holding duration while it insures equities and real assets when it does not.

**When it fails.**

- An inflation shock flips the correlation faster than a 63–126 day window can see — proxy `rates_rising`
- Central-bank buying lifts stocks and bonds together, so leaving bonds gives up their rally — proxy `qe_expanding`
- A deep equity crash turns the correlation negative again within weeks — proxy `equity_bear`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `stock_bond_hmm_regime` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | TLT, IEF, TIP, GLD, GSG |
| inputs | etf_bars: SPY, TLT, IEF, TIP, GLD, GSG; fred: DTB3 |
| n_trials (declared) | 12 |
| sample | 2006-04-05 → 2025-04-25 (5 instruments) |
| spec hash | `db0b9ffbc9de` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `macro_regime`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.001 | -0.02 | 0.510 | -0.19 | 47.35% | 4773 |

Incremental ic after removing the baselines: 0.015 (t 0.52). Joint spanning α of the signal book vs the baselines: -1.52% per year, t -1.19.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.001 | -0.09 | -0.09 |
| 5d | 0.001 | 0.10 | -0.03 |
| 21d | -0.001 | -0.02 | -0.19 |
| 63d | -0.013 | -0.26 | 0.41 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.093 | -0.38 | no |
| inverse_vol | 0.083 | -0.75 | no |
| momentum_12_1 | 0.038 | -0.87 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.073 | 1.90 | 2387 |
| second_half | -0.075 | -2.01 | 2386 |
| high_vol | -0.019 | -0.42 | 2044 |
| low_vol | 0.013 | 0.40 | 2729 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.59% | 7.26% | -0.22 |
| equal_weight_long | 2.42% | 7.56% | 0.32 |
| long_flat (net) | 1.34% | 9.75% | 0.14 |

Correction, 2026-12-24: the rows above count the days before the first trade (2006-05-08; 15% of the sample) as days with zero return, which makes returns and volatility too small. From the first trade: equal_weight_long 2.84% a year, volatility 8.20%, Sharpe 0.35; signal -1.87%, 7.87%, -0.24; long_flat 1.57%, 10.58%, 0.15. The gates do not use this table, so the verdict is unchanged.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.38；equal_weight ×1.32；long_flat ×1.03。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_hmm_inputs](report_assets/feature_hmm_inputs.png)

![feature_filtered_rho](report_assets/feature_filtered_rho.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/stock_bond_hmm_regime_idea001/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/stock_bond_hmm_regime_idea001/signal.yaml
```
