<!-- research-pack fingerprint: 1443eeccc9e462b8 spec: def9b1063282 clock: 2025-04-26 -->
# stock_bond_corr_regime_idea001 — quick screen: **FAIL**

Ideas IDEA-001 · family `macro_regime` · research clock 2025-04-26 · recorded by `backfill-replay` · fingerprint `1443eeccc9e462b8`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

IDEA-001: the trailing 126-day SPY-TLT daily-return correlation rho is the growth-vs-inflation shock-mix regime. Duration ETFs (TLT, IEF) score -rho (hold them while they hedge equities); real-asset diversifiers (TIP, GLD, GSG) score +rho (hold them when bonds stop hedging). Continuous score, monthly horizon and rebalance.

## Thesis

<!-- thesis: c3bc46540e4f -->

**Economic rationale.** The trailing stock-bond correlation reveals which shock dominates: while it is negative, duration hedges equities and earns its premium; while it is positive, inflation shocks hit both, and real assets diversify instead.

**What it earns — Risk premium.** The diversification premium for holding the state in which stocks and bonds fall together; as a conditioner it earns by timing that risk — holding duration while it insures equities and real assets when it does not.

**When it fails.**

- An inflation shock flips the correlation faster than a 63–126 day window can see — proxy `rates_rising`
- Central-bank buying lifts stocks and bonds together, so leaving bonds gives up their rally — proxy `qe_expanding`
- A deep equity crash turns the correlation negative again within weeks — proxy `equity_bear`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `stock_bond_corr_regime` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | TLT, IEF, TIP, GLD, GSG |
| inputs | etf_bars: SPY, TLT, IEF, TIP, GLD, GSG; fred: DTB3 |
| n_trials (declared) | 12 |
| sample | 2003-07-03 → 2025-04-25 (5 instruments) |
| spec hash | `def9b1063282` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `macro_regime`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.002 | 0.08 | 0.468 | 0.13 | 44.52% | 5467 |

Incremental ic after removing the baselines: 0.005 (t 0.20). Joint spanning α of the signal book vs the baselines: -2.08% per year, t -1.64.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.001 | -0.10 | -0.10 |
| 5d | -0.001 | -0.07 | -0.08 |
| 21d | 0.002 | 0.08 | 0.13 |
| 63d | 0.007 | 0.13 | 0.31 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.093 | -0.51 | no |
| inverse_vol | 0.083 | -0.92 | no |
| momentum_12_1 | 0.038 | -1.12 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.001 | -0.01 | 2734 |
| second_half | 0.005 | 0.18 | 2733 |
| high_vol | -0.030 | -0.54 | 2044 |
| low_vol | 0.022 | 0.72 | 3423 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.59% | 7.53% | -0.21 |
| equal_weight_long | 2.97% | 7.99% | 0.37 |
| long_flat (net) | 1.97% | 10.03% | 0.20 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.33；equal_weight ×1.25；long_flat ×1.00。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_rho](report_assets/feature_rho.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/stock_bond_corr_regime_idea001/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/stock_bond_corr_regime_idea001/signal.yaml
```
