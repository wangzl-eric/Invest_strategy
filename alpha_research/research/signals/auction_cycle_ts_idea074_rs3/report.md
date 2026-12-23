<!-- research-pack fingerprint: d6fc1a4cedf92563 spec: 8d054bd3c7f8 clock: 2025-09-30 -->
# auction_cycle_ts_idea074_rs3 — quick screen: **FAIL**

| Raw, against cash (DX93) | Sharpe | Return / yr | Max drawdown |
|---|---|---|---|
| Strategy: long-only book `long_flat`, net of per ETF, 2-2 bp, no-trade band 0.25 of a slot | 0.20 | 2.7% | -30.0% |
| Same-beta hold: -0.06 × SPY + 1.06 × cash | -0.57 | 1.0% | -7.7% |

_Cash = DTB3 as a simple rate per trading session (/252). 2002-08-01 → 2025-09-30, 5,829 sessions. Display only: no gate reads these numbers (DX93)._

Ideas IDEA-074 · family `flow_positioning` · research clock 2025-09-30 · recorded by `screen` · fingerprint `d6fc1a4cedf92563`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Paper-style table (DX43)

Fixed split `fixed_calendar`: train 2002-08-02 → 2021-12-22 (3440 days, last 2 purged), validation 2022-01-04 → 2025-09-24 (660 days, report only); test = the final run only. Gate statistic `ic`; the **full** column is what the gates use.

| | train IC | ICIR | NW t | win | validation IC | ICIR | NW t | win | **full IC** | NW t |
|---|---|---|---|---|---|---|---|---|---|---|
| **signal** | +0.0216 | 0.045 | 2.59 | 43% | -0.0111 | -0.019 | -0.48 | 46% | **+0.0162** | 2.06 |
| equal_weight (gate baseline) | +0.0313 | 0.036 | 2.13 | 54% | -0.0629 | -0.061 | -1.62 | 47% | **+0.0245** | 2.06 |
| inverse_vol (gate baseline) | +0.0261 | 0.035 | 2.05 | 54% | -0.0421 | -0.060 | -1.59 | 48% | **+0.0198** | 1.99 |
| momentum_12_1 (gate baseline) | +0.0064 | 0.007 | 0.40 | 53% | +0.0173 | 0.016 | 0.41 | 52% | **+0.0127** | 0.99 |
| reversal_1m (display baseline) | +0.0124 | 0.011 | 0.64 | 51% | -0.0181 | -0.014 | -0.38 | 49% | **-0.0020** | -0.14 |
| ts_momentum (display baseline) | +0.0147 | 0.019 | 1.10 | 53% | +0.0315 | 0.036 | 0.95 | 53% | **+0.0183** | 1.70 |

Red flags (display only, no gate; copy onto the IDEAS card):

- <span style="color:red">**signal ic changes sign: train +0.0216, validation -0.0111**</span>
- <span style="color:red">**equal_weight beats the signal on full (+0.0245 vs +0.0162)**</span>
- <span style="color:red">**inverse_vol beats the signal on full (+0.0198 vs +0.0162)**</span>
- <span style="color:red">**momentum_12_1 beats the signal on validation (+0.0173 vs -0.0111)**</span>
- <span style="color:red">**ts_momentum beats the signal on full (+0.0183 vs +0.0162)**</span>
- <span style="color:red">**ts_momentum beats the signal on validation (+0.0315 vs -0.0111)**</span>

## Hypothesis

Treasury auction cycle (IDEA-074): per Treasury ETF, -1 on the announced weekdays up to an auction of its maturity bucket and +1 on the auction session and the four after (5 sessions each side, clipped), NaN on the month-end and pre-payroll sessions. Next-session horizon, daily rebalance, time series within each ETF. Rule set 3: no-trade band and measured per-ETF costs.

## Thesis

<!-- thesis: 12a06aee7835 -->

**Economic rationale.** Auction supply is forced and price-insensitive: the Treasury fixes amount and date in advance and sells at whatever price clears. Dealers with limited balance sheet hold the new paper until end investors arrive and ask a concession for it, built in the sessions before the auction and paid back in the sessions after it.

**What it earns — Risk premium.** A liquidity-provision premium for holding the auctioned maturity's duration through the auction window, paid by the Treasury through a higher clearing yield and by investors who need the new issue at once; the holder bears the inventory risk dealers want to shed.

**When it fails.**

- Investment funds and other non-dealers buy more of each auction directly, so dealers carry less and need a smaller concession — not measured: no regime proxy marks it; the EDA read the primary-dealer share from the lake's auction results (median 46% in 2008-2014, 21% in 2015-2025), a slow trend rather than a regime
- The Federal Reserve buys Treasuries in the secondary market and absorbs the new supply — proxy `qe_expanding`
- Rate news swamps a concession of one or two basis points in daily open-to-open returns — proxy `high_vol`
- At the zero lower bound the five- and seven-year yields move little, so IEI's concession in price terms shrinks — proxy `zero_rates`
- The concession sits in the on-the-run issue while each ETF holds its whole maturity bucket, so the trace in the ETF is diluted — not measured: daily ETF prices cannot separate the on-the-run issue from the rest of the bucket; the EDA bounds it by each ETF's R-squared on its maturity's yield (0.53 to 0.92)

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `treasury_auction_cycle` |
| scope / kind | time_series / direction |
| primary horizon / rebalance | 1d / 1d |
| universe | IEI, IEF, TLT, TIP |
| inputs | etf_bars: IEI, IEF, TLT, TIP; fred: DTB3; treasury_auction_calendar: 5Y, 7Y, 10Y, 20Y, 30Y, TIPS5Y, TIPS10Y, TIPS20Y, TIPS30Y |
| n_trials (declared) | 11 |
| sample | 2002-08-02 → 2025-09-24 (4 instruments) |
| spec hash | `8d054bd3c7f8` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `flow_positioning`) | 0.035 | ≤ 0.067 | yes |
| beats every baseline | failed: equal_weight, inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | 0.7 days | ≥ 1 days | no |
| baseline rule | joint spanning α t 0.46 | > 1.645 against the baselines together | — |
| non-overlapping t | 2.10 | ≥ 1.282 | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.016 | 2.07 | 0.019 | 2.10 | 43.15% | 4102 |

Incremental ic after removing the baselines: 0.017 (t 2.14). Joint spanning α of the signal book vs the baselines: 0.49% per year, t 0.46.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.016 | 2.07 | 2.10 |
| 5d | -0.002 | -0.19 | -1.05 |
| 21d | -0.009 | -1.35 | 0.10 |
| 63d | -0.008 | -1.47 | -0.98 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.024 | 0.46 | no |
| inverse_vol | 0.020 | 0.41 | no |
| momentum_12_1 | 0.013 | 0.85 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.023 | 2.04 | 2051 |
| second_half | 0.010 | 0.86 | 2051 |
| high_vol | 0.017 | 1.03 | 1529 |
| low_vol | 0.016 | 2.02 | 2573 |

## Books

Traded at the next open, per ETF, 2-2 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 0.98% | 5.23% | 0.19 |
| equal_weight_long | 1.10% | 4.66% | 0.24 |
| long_flat (net) | 1.51% | 6.12% | 0.25 |

- **No-trade band**: 0.25 of an equal slot (median 6.25% of the book over 4 instruments), on every costed book; a holding outside it trades to the band's edge; books start flat. Annual one-way turnover of the signal book 87.3× banded against 98.2× at the target. On days when the signal is flat the band still held part of the old position: 0.22 of the book gross on average, on the 39.7% of days with a zero target (audit, 2026-12-23).
- **Cost**: each ETF's measured one-way cost, per ETF, 2-2 bp (half the spread + IBKR tiered fees at 25,000 USD an order: design capital 100,000 over the spec's 4 instruments (G70's order size rule); floor 2 bp, 4 ETFs on it; table `etf_screen_costs_20261207.csv`). Every ETF is in the table.

**Net at 2× the charged cost (per ETF, 4-4 bp), shown, not gated**

| Book | 1× Sharpe | 2× Sharpe | 2× ann. return |
|---|---|---|---|
| signal (net) | 0.19 | -0.15 | -0.8% |
| long_flat (net) | 0.25 | 0.04 | 0.3% |
| joint spanning α t | 0.46 | -1.18 | -1.3% |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×1.91；equal_weight ×2.15；long_flat ×1.63。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_cycle_score](report_assets/feature_cycle_score.png)

![feature_blocked_by_controls](report_assets/feature_blocked_by_controls.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/auction_cycle_ts_idea074_rs3/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/auction_cycle_ts_idea074_rs3/signal.yaml
```
