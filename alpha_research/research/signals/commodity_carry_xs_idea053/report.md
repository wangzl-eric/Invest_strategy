<!-- research-pack fingerprint: a94cb0ac7c65f9f5 spec: b2237c6708d3 clock: 2025-03-25 -->
# commodity_carry_xs_idea053 — quick screen: **FAIL**

Ideas IDEA-053 · family `carry` · research clock 2025-03-25 · recorded by `screen` · fingerprint `a94cb0ac7c65f9f5`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Annualised front-to-next log carry of each ETF's underlying CME futures curve (positive = backwardation), ranked across USO, UNG, GLD, SLV and CPER. Monthly horizon and rebalance.

## Thesis

<!-- thesis: 962a7f65026e -->

**Economic rationale.** Hedging producers sell futures and thin inventories lift spot above futures, so the long holder of a backwardated curve is paid through the roll; across USO, UNG, GLD, SLV and CPER, the most backwardated underlying curve should earn the most over the next month.

**What it earns — Risk premium.** An insurance premium paid by hedging producers and a scarcity premium for bearing the price risk of a commodity with thin inventories; the long holder bears the risk that a glut or a demand collapse ends the scarcity.

**When it fails.**

- A demand collapse floods every market and backwardated curves flip to contango (2008, 2020) — proxy `equity_bear`
- A dollar rally pushes every dollar-priced commodity down together, swamping the cross-section — proxy `dollar_rally`
- The backwardation is a one-off front-month delivery squeeze rather than scarcity — not measured: no inventory or delivery data in the lake

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `commodity_curve_carry` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | USO, UNG, GLD, SLV, CPER |
| inputs | etf_bars: USO, UNG, GLD, SLV, CPER; futures_curve: CL, NG, GC, SI, HG; fred: DTB3 |
| n_trials (declared) | 8 |
| sample | 2010-07-01 → 2025-03-25 (5 instruments) |
| spec hash | `b2237c6708d3` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `carry`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | > 126 days (the IC never halves within the lag grid) | ≥ 21 days | yes |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.003 | 0.10 | 0.461 | 0.23 | 46.74% | 3684 |

Incremental rank_ic after removing the baselines: -0.052 (t -1.78). Joint spanning α of the signal book vs the baselines: 2.70% per year, t 0.47.

Note, 2026-12-23: silver and copper have no carry value for most of September and December, so the daily ranking then covers three funds, not five. Every month-end has all five, so the book is not affected.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.009 | 0.92 | 0.93 |
| 5d | 0.012 | 0.70 | 1.60 |
| 21d | 0.003 | 0.10 | 0.23 |
| 63d | 0.045 | 1.01 | 0.84 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | 0.048 | 0.51 | no |
| momentum_12_1 | 0.023 | 0.68 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.014 | 0.32 | 1842 |
| second_half | -0.008 | -0.19 | 1842 |
| high_vol | 0.075 | 1.72 | 1429 |
| low_vol | -0.043 | -1.11 | 2255 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 4.85% | 23.14% | 0.21 |
| equal_weight_long | 0.01% | 19.35% | 0.00 |
| top_1 (net) | -2.39% | 34.61% | -0.07 |
| top_minus_ew_net | -2.41% | 27.05% | -0.09 |

![cumulative](report_assets/cumulative.png)

## Signal construction

![scores](report_assets/scores.png)

![feature_CL_carry](report_assets/feature_CL_carry.png)

![feature_NG_carry](report_assets/feature_NG_carry.png)

![feature_GC_carry](report_assets/feature_GC_carry.png)

![feature_SI_carry](report_assets/feature_SI_carry.png)

![feature_HG_carry](report_assets/feature_HG_carry.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/commodity_carry_xs_idea053/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/commodity_carry_xs_idea053/signal.yaml
```
