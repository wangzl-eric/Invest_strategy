<!-- research-pack fingerprint: d0e693989cd879e0 spec: 689f35810c6c clock: 2025-03-25 -->
# oil_beta_diffusion_idea055 — quick screen: **FAIL**

Ideas IDEA-055 · family `macro_regime` · research clock 2025-03-25 · recorded by `screen` · fingerprint `d0e693989cd879e0`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Each core equity ETF's partial oil beta (252-session OLS on SPY and USO daily log returns) times USO's 21-session log change, ranked across the 12 ETFs: positive = oil's recent move should lift this market relative to the others. Monthly horizon and rebalance.

## Thesis

<!-- thesis: 41ca84bb6380 -->

**Economic rationale.** An oil move changes producers' and consumers' earnings in opposite directions, and the split across whole equity markets runs through their sector mix and trade balance, which investors who watch their own market price in only gradually; after an oil move, the markets most exposed to it beyond the market factor should keep drifting the same way relative to the others over the next month.

**What it earns — Mispricing.** Each market's oil exposure beyond the market factor is underpriced right after an oil move and corrected over the next weeks, because attention to a second-order macro channel is limited and a relative bet across whole markets carries country and style risk that limits the arbitrage.

**When it fails.**

- Oil moves on global demand news that lifts every market together, so the relative exposure is small against the shared move — not measured: no demand-versus-supply decomposition of oil shocks in the lake
- A market-wide crash makes every market's moves dominated by the common factor — proxy `equity_bear`
- The effect was published and is now priced at once (post-publication decay) — proxy `post_2021`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `oil_beta_diffusion` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, EFA, EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO |
| inputs | etf_bars: USO, SPY, IWM, EFA, EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO; fred: DTB3 |
| n_trials (declared) | 24 |
| sample | 2007-04-12 → 2025-03-25 (12 instruments) |
| spec hash | `689f35810c6c` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `macro_regime`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.013 | -0.63 | 0.737 | -0.26 | 48.19% | 4493 |

Incremental rank_ic after removing the baselines: -0.007 (t -0.46). Joint spanning α of the signal book vs the baselines: -1.25% per year, t -1.06.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.001 | 0.15 | 0.16 |
| 5d | 0.011 | 1.02 | -0.08 |
| 21d | -0.013 | -0.63 | -0.26 |
| 63d | -0.040 | -1.80 | -0.51 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | -0.009 | -1.18 | no |
| momentum_12_1 | -0.008 | -1.05 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.001 | 0.04 | 2247 |
| second_half | -0.026 | -1.19 | 2246 |
| high_vol | -0.015 | -0.47 | 1682 |
| low_vol | -0.011 | -0.44 | 2811 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.42% | 5.59% | -0.25 |
| equal_weight_long | 7.01% | 19.69% | 0.36 |
| top_4 (net) | 6.29% | 20.64% | 0.30 |
| top_minus_ew_net | -0.72% | 5.36% | -0.14 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.79；equal_weight ×0.51；top_4 ×0.48。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_oil_move](report_assets/feature_oil_move.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/oil_beta_diffusion_idea055/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/oil_beta_diffusion_idea055/signal.yaml
```
