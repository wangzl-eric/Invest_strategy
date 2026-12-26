<!-- research-pack fingerprint: f2dd76946b9c2d4b spec: 156a510dfa6a clock: 2025-03-25 -->
# bab_equity_xs_idea008 — quick screen: **FAIL**

Ideas IDEA-008 · family `defensive_vol` · research clock 2025-03-25 · recorded by `backfill-replay` · fingerprint `f2dd76946b9c2d4b`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml); pre-registration: [`preregistration.md`](preregistration.md).

## Hypothesis

Betting against beta across the lake's equity ETFs: score = minus the Frazzini-Pedersen ex-ante beta to SPY (1y daily vol, 5y 3-day correlation, shrunk 0.6 toward 1). Cross-sectional, monthly horizon and rebalance. Tests the raw-return (strong) form of the leverage-aversion premium: low-beta equity ETFs earn at least as much as high-beta ones.

## Thesis

<!-- thesis: 2f908695ecd5 -->

**Economic rationale.** Investors who cannot borrow buy high-beta equity ETFs to reach their return targets, bidding them up; in the raw-return form tested here, low-beta equity ETFs should earn at least as much as high-beta ones.

**What it earns — Risk premium and mispricing.** A risk premium for bearing the funding and margin-call risk constrained investors cannot bear, and a mispricing: high-beta assets are overpriced by leverage-constrained buyers.

**When it fails.**

- Funding tightens and levered holders are forced to de-lever — proxy `hiking_cycle`
- A calm, high-beta melt-up, when the reach for beta is strongest — proxy `low_vol`
- High-beta assets rebound sharply after a bear market — proxy `bear_rebound`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `betting_against_beta` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, IWD, IWN, IWO, QUAL, USMV, EFA, VGK, EWJ, EEM, INDA |
| inputs | etf_bars: SPY, IWM, IWD, IWN, IWO, QUAL, USMV, EFA, VGK, EWJ, EEM, INDA; fred: DTB3 |
| n_trials (declared) | 7 |
| sample | 2000-12-26 → 2025-03-25 (12 instruments) |
| spec hash | `156a510dfa6a` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `defensive_vol`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.018 | -0.78 | 0.783 | -0.41 | 48.01% | 5470 |

Incremental rank_ic after removing the baselines: -0.022 (t -1.23). Joint spanning α of the signal book vs the baselines: -1.12% per year, t -1.07.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.007 | -1.16 | -1.13 |
| 5d | -0.013 | -1.11 | -1.23 |
| 21d | -0.018 | -0.78 | -0.41 |
| 63d | -0.020 | -0.57 | 0.26 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | -0.001 | -0.99 | no |
| momentum_12_1 | 0.004 | -1.33 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.009 | -0.25 | 2735 |
| second_half | -0.027 | -0.92 | 2735 |
| high_vol | -0.098 | -2.84 | 1805 |
| low_vol | 0.022 | 0.76 | 3665 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.48% | 6.86% | -0.22 |
| equal_weight_long | 6.01% | 18.37% | 0.33 |
| top_4 (net) | 5.76% | 16.67% | 0.35 |
| top_minus_ew_net | -0.25% | 4.72% | -0.05 |

Correction, 2026-12-24: the rows above count the days before the first trade (2001-01-04; 11% of the sample) as days with zero return, which makes returns and volatility too small. From the first trade: equal_weight_long 6.76% a year, volatility 19.48%, Sharpe 0.35; signal -1.66%, 7.27%, -0.23; top_4 6.48%, 17.68%, 0.37. The gates do not use this table, so the verdict is unchanged.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.46；equal_weight ×0.54；top_4 ×0.60。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_fp_beta](report_assets/feature_fp_beta.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/bab_equity_xs_idea008/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/bab_equity_xs_idea008/signal.yaml
```
