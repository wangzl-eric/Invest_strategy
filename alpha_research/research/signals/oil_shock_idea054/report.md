<!-- research-pack fingerprint: a5c26a93ae7aef4b spec: 667a0b7472e2 clock: 2025-03-25 -->
# oil_shock_idea054 — quick screen: **FAIL**

Ideas IDEA-054 · family `macro_regime` · research clock 2025-03-25 · recorded by `screen` · fingerprint `a5c26a93ae7aef4b`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Minus the 21-session log change of USO (front-month crude oil), the same score on SPY, EFA, VGK, EWJ, INDA and EEM: positive = oil has fallen. Monthly horizon and rebalance.

## Thesis

<!-- thesis: ff875e5fb91e -->

**Economic rationale.** An oil price change moves most firms' costs and households' spending power, but its effect on each firm's earnings is indirect, so equity investors price it in over weeks; after oil has fallen over a month, broad equity ETFs of oil consumers should earn more over the next month.

**What it earns — Mispricing.** Equity investors under-react to oil news for non-energy earnings; the index's oil exposure is underpriced at first and corrected over the next month, because the information diffuses slowly and arbitraging a whole index on a macro signal carries full market risk.

**When it fails.**

- Oil rises because global demand is strong, so earnings rise with it and the tax is outweighed — not measured: no demand-versus-supply decomposition of oil shocks in the lake
- A market-wide crash dominates every macro input — proxy `equity_bear`
- The market has learned the effect since publication and prices oil news at once — proxy `post_2021`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `oil_shock` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, EFA, VGK, EWJ, INDA, EEM |
| inputs | etf_bars: USO, SPY, EFA, VGK, EWJ, INDA, EEM; fred: DTB3 |
| n_trials (declared) | 8 |
| sample | 2006-06-30 → 2025-03-25 (6 instruments) |
| spec hash | `667a0b7472e2` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `macro_regime`) | 0.914 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | 7.3 days | ≥ 21 days | no |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.050 | 0.74 | 0.229 | -0.23 | 50.88% | 4691 |

Incremental ic after removing the baselines: 0.054 (t 0.79). Joint spanning α of the signal book vs the baselines: -2.85% per year, t -0.77.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.014 | 0.59 | 0.58 |
| 5d | 0.034 | 0.84 | 0.33 |
| 21d | 0.050 | 0.74 | -0.23 |
| 63d | 0.091 | 0.89 | 1.17 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.095 | -0.80 | no |
| inverse_vol | 0.065 | -0.80 | no |
| momentum_12_1 | -0.042 | -0.32 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.045 | -0.63 | 2346 |
| second_half | 0.145 | 1.29 | 2345 |
| high_vol | 0.094 | 0.52 | 1606 |
| low_vol | 0.027 | 0.70 | 3085 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.28% | 17.81% | -0.07 |
| equal_weight_long | 6.19% | 17.80% | 0.35 |
| long_flat (net) | 2.46% | 14.30% | 0.17 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×0.56；equal_weight ×0.56；long_flat ×0.70。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_oil_level](report_assets/feature_oil_level.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/oil_shock_idea054/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/oil_shock_idea054/signal.yaml
```
