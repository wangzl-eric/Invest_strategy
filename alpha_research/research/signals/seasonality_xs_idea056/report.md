<!-- research-pack fingerprint: a8951dc201ec9a8c spec: 9a7add103cfe clock: 2025-03-25 -->
# seasonality_xs_idea056 — quick screen: **FAIL**

Ideas IDEA-056 · family `flow_positioning` · research clock 2025-03-25 · recorded by `screen` · fingerprint `a8951dc201ec9a8c`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Each core equity ETF's mean log return over the 21 sessions that followed today's date in each of up to 20 earlier years (at least 5), minus its own average 21-session return over those years, ranked across the 12 ETFs. Monthly horizon and rebalance.

## Thesis

<!-- thesis: ae71270704aa -->

**Economic rationale.** Some risks are concentrated at fixed points of the calendar (earnings and dividend seasons, fiscal year ends, tax dates, index and mandate reviews), and equity markets differ in how exposed they are to each one, so the premium a market pays is not spread evenly through the year and its same-window return in earlier years, net of its average, predicts its coming window relative to the others.

**What it earns — Risk premium.** The holder bears each market's calendar-concentrated risk (announcement-season news, year-end funding and tax selling) in the months it falls and is paid by investors who want to be out of those months; the recurring part is compensation rather than a forecasting error, which is why it repeats year after year.

**When it fails.**

- A market-wide crash, when the common factor swamps any seasonal difference across markets — proxy `equity_bear`
- High volatility, when a month's noise dwarfs a seasonal spread of a fraction of a percent — proxy `high_vol`
- The effect was published and is now traded away (post-publication decay) — proxy `post_2021`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `same_window_seasonality` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | SPY, IWM, EFA, EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO |
| inputs | etf_bars: SPY, IWM, EFA, EEM, EWJ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO; fred: DTB3 |
| n_trials (declared) | 14 |
| sample | 1998-01-26 → 2025-03-25 (12 instruments) |
| spec hash | `9a7add103cfe` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `flow_positioning`) | 0.923 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | 11.5 days | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.016 | 0.85 | 0.198 | -0.19 | 50.22% | 4962 |

Incremental rank_ic after removing the baselines: 0.006 (t 0.35). Joint spanning α of the signal book vs the baselines: -1.19% per year, t -1.30.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.002 | -0.29 | -0.29 |
| 5d | 0.002 | 0.22 | 0.57 |
| 21d | 0.016 | 0.85 | -0.19 |
| 63d | -0.010 | -0.63 | -1.26 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | -0.001 | -1.28 | no |
| momentum_12_1 | 0.004 | -1.30 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.016 | -0.60 | 2481 |
| second_half | 0.047 | 1.87 | 2481 |
| own volatility above its past median (high_vol) | -0.012 | -0.45 | 2124 |
| own volatility below its past median (low_vol) | 0.036 | 1.52 | 2838 |

high_vol here is the ETFs' own 63-day volatility above its past median. The fail test uses the same name for another thing: VIX above 25. The two rows are not the same days.

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -1.19% | 5.80% | -0.20 |
| equal_weight_long | 5.59% | 18.18% | 0.31 |
| top_4 (net) | 4.42% | 18.60% | 0.24 |
| top_minus_ew_net | -1.17% | 3.73% | -0.31 |

Correction, 2026-12-24: the rows above count the days before each book's first trade as days with zero return (equal weight from 1998-01-28, 16% of the sample before it; the signal from 2001-03-28, 25%), which makes returns and volatility too small. Each from its own first trade: equal_weight_long 6.62% a year, volatility 19.79%, Sharpe 0.34; signal -1.59%, 6.71%, -0.24; top_4 5.23%, 20.25%, 0.26. The gates do not use this table, so the verdict is unchanged.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.73；equal_weight ×0.55；top_4 ×0.54。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_n_years](report_assets/feature_n_years.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/seasonality_xs_idea056/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/seasonality_xs_idea056/signal.yaml
```
