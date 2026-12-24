<!-- research-pack fingerprint: 76edcba05ea63027 spec: f656fc18204e clock: 2025-03-25 -->
# lt_reversal_country_idea062 — quick screen: **FAIL**

Ideas IDEA-062 · family `value` · research clock 2025-03-25 · recorded by `screen` · fingerprint `76edcba05ea63027`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Long-horizon reversal across national equity markets: each country ETF's total return from 60 to 12 months ago, sign flipped, ranked across the 22 single-country ETFs of the theme pool plus SPY. Positive = a long-run loser. Monthly horizon and rebalance.

## Thesis

<!-- thesis: 0befe01461c9 -->

**Economic rationale.** Investors who judge managers and allocations on three- to five-year records cut markets that have done badly for years and add to those that have done well, whatever their value; the long-run loser ends up priced below its cash flows and recovers against the others as the cash flows arrive and patient buyers return.

**What it earns — Risk premium and mispricing.** Mispricing: career and redemption pressure push holders out of long-run losers and into long-run winners regardless of value, so losers are under-priced and winners over-priced. Risk premium: the buyer of a long-run loser holds a market in distress (currency, bank and political risk) and is paid for bearing it when benchmarked investors cannot.

**When it fails.**

- A global equity bear market hits every market and the distressed losers fall furthest — proxy `equity_bear`
- A dollar rally pushes emerging-market losers lower through their currencies and dollar debt — proxy `dollar_rally`
- The loser is in lasting decline (banking collapse, capital controls), so its low price is right — not measured: no regime proxy separates a structural break from an overshoot ex ante
- The effect is published and allocators now buy long-run losers at once (post-publication decay) — proxy `post_2021`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `lt_reversal_xs` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, EWJ, INDA, FXI, EWT, EWY, EWZ, EWW, EWC, EWU, EWG, EWQ, EWL, EWA, EWH, EZA, EWS, EWI, EWP, VNM, KSA, EIDO |
| inputs | etf_bars: SPY, EWJ, INDA, FXI, EWT, EWY, EWZ, EWW, EWC, EWU, EWG, EWQ, EWL, EWA, EWH, EZA, EWS, EWI, EWP, VNM, KSA, EIDO; fred: DTB3 |
| n_trials (declared) | 20 |
| sample | 2001-03-15 → 2025-03-25 (22 instruments) |
| spec hash | `f656fc18204e` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `value`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.047 | -3.13 | 0.999 | -2.41 | 42.90% | 6021 |

Incremental rank_ic after removing the baselines: -0.023 (t -1.82). Joint spanning α of the signal book vs the baselines: -2.02% per year, t -1.96.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.008 | -2.00 | -1.98 |
| 5d | -0.020 | -2.69 | -1.78 |
| 21d | -0.047 | -3.13 | -2.41 |
| 63d | -0.076 | -2.90 | -1.88 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | 0.006 | -1.81 | no |
| momentum_12_1 | 0.010 | -2.03 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.075 | -3.38 | 3011 |
| second_half | -0.020 | -0.97 | 3010 |
| high_vol | -0.057 | -2.42 | 2429 |
| low_vol | -0.041 | -2.14 | 3592 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.95% | 6.49% | -0.30 |
| equal_weight_long | 6.40% | 18.41% | 0.35 |
| top_7 (net) | 4.54% | 18.68% | 0.24 |
| top_minus_ew_net | -1.86% | 5.09% | -0.37 |

Correction, 2026-12-24: the rows above count the days before the first trade (2001-03-19; 17% of the sample) as days with zero return, which makes returns and volatility too small. From the first trade: equal_weight_long 7.73% a year, volatility 20.24%, Sharpe 0.38; signal -2.35%, 7.13%, -0.33; top_7 5.48%, 20.54%, 0.27. The gates do not use this table, so the verdict is unchanged.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.54；equal_weight ×0.54；top_7 ×0.54。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_lt_return](report_assets/feature_lt_return.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/lt_reversal_country_idea062/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/lt_reversal_country_idea062/signal.yaml
```
