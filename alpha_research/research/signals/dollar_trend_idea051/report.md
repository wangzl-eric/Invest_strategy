<!-- research-pack fingerprint: 52979ab01f905f0b spec: 7c5b5f792e13 clock: 2025-03-25 -->
# dollar_trend_idea051 — quick screen: **FAIL**

Ideas IDEA-051 · family `macro_regime` · research clock 2025-03-25 · recorded by `screen` · fingerprint `52979ab01f905f0b`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Minus the 63-session log change of the broad trade-weighted dollar (FRED DTWEXBGS), the same score on every non-US equity and EM debt ETF: positive = the dollar has been falling. Monthly horizon, monthly rebalance.

## Thesis

<!-- thesis: a5c84d9f220c -->

**Economic rationale.** A falling dollar loosens credit for dollar-indebted borrowers and dollar-funded banks outside the US, slowly, so a quarter of dollar weakness should lift non-US equities and EM debt (EFA, VGK, EWJ, EEM, INDA, EMB) over the next month.

**What it earns — Risk premium and mispricing.** A risk premium for holding non-US assets through the global dollar-funding cycle, paid by dollar-indebted borrowers and dollar-funded banks who must cut risk when the dollar rises; and a mispricing, because USD-benchmarked investors treat the currency leg as noise rather than as the funding state it is.

**When it fails.**

- The dollar falls on US-specific bad news while global risk assets fall with it — proxy `equity_bear`
- The dollar's move reflects Fed hikes rather than global funding — proxy `hiking_cycle`
- Borrowers shift to local-currency debt and the funding channel weakens — not measured: no currency composition of non-US debt in the lake

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `dollar_trend` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 21d / 21d |
| universe | EFA, VGK, EWJ, EEM, INDA, EMB |
| inputs | etf_bars: EFA, VGK, EWJ, EEM, INDA, EMB; fred: DTWEXBGS, DTB3 |
| n_trials (declared) | 12 |
| sample | 2006-04-04 → 2025-03-25 (6 instruments) |
| spec hash | `7c5b5f792e13` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `macro_regime`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.038 | -0.64 | 0.739 | -0.30 | 51.91% | 4752 |

Incremental ic after removing the baselines: -0.022 (t -0.38). Joint spanning α of the signal book vs the baselines: 6.58% per year, t 2.12.

Note, 2026-12-23: the dollar index is released once a week, but the test took every value as known one day later, so most days used it too early. The result is negative all the same and the FAIL stands.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.014 | -0.55 | -0.58 |
| 5d | -0.026 | -0.60 | -0.36 |
| 21d | -0.038 | -0.64 | -0.30 |
| 63d | -0.059 | -0.74 | -0.77 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.081 | 1.94 | no |
| inverse_vol | 0.040 | 2.01 | no |
| momentum_12_1 | -0.043 | 1.34 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.005 | 0.05 | 2376 |
| second_half | -0.082 | -1.40 | 2376 |
| high_vol | -0.100 | -0.57 | 1492 |
| low_vol | -0.010 | -0.32 | 3260 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 4.23% | 15.85% | 0.27 |
| equal_weight_long | 4.80% | 15.85% | 0.30 |
| long_flat (net) | 4.51% | 8.49% | 0.53 |

Correction, 2026-12-27: both books were booked with the dollar index known one day after its date, but the Federal Reserve releases a week of values at once, on the Monday after. With the release dates signal earns 2.80%, 15.84%, 0.18 in this table and long_flat 3.71%, 9.38%, 0.40; the first purchase moves from the open of 2006-04-05 to the open of 2006-05-05 (first day with a return: 2006-04-06 and 2006-05-08). The run, its files, the pictures and the numbers above this table (the ic and the 6.58% of the joint spanning) are as recorded and still use the early dates: a failed test is not run again. No gate reads this table, so the FAIL is unchanged. Corrected days: `knowledge/studies/2026-12-24_what_gets_in/correct_051.py`.

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×0.63；equal_weight ×0.63；long_flat ×1.18。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_dollar_level](report_assets/feature_dollar_level.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/dollar_trend_idea051/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/dollar_trend_idea051/signal.yaml
```
