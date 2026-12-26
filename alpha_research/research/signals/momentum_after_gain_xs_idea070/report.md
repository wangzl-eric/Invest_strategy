<!-- research-pack fingerprint: 1f723cbe9ad1f1ea spec: 5841d4e5e602 clock: 2025-09-30 -->
# momentum_after_gain_xs_idea070 — quick screen: **PASS**

| Raw, against cash (DX93) | Sharpe | Return / yr | Max drawdown |
|---|---|---|---|
| Strategy: long-only book `top_25`, net of per ETF, 3-14 bp, no-trade band 0.25 of a slot | 0.21 | 3.7% | -48.2% |
| Same-beta hold: 0.63 × SPY + 0.37 × cash | 0.44 | 6.5% | -38.2% |

_Cash = DTB3 as a simple rate per trading session (/252). 2001-02-05 → 2025-09-30, 6,200 sessions. Display only: no gate reads these numbers (DX93)._

Ideas IDEA-070 · family `xs_momentum` · research clock 2025-09-30 · recorded by `screen` · fingerprint `1f723cbe9ad1f1ea`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Paper-style table (DX43)

Fixed split `fixed_calendar`: train 2001-02-02 → 2021-10-26 (2952 days, last 22 purged), validation 2022-01-03 → 2025-08-28 (493 days, report only); test = the final run only. Gate statistic `rank_ic`; the **full** column is what the gates use.

| | train IC | ICIR | NW t | win | validation IC | ICIR | NW t | win | **full IC** | NW t |
|---|---|---|---|---|---|---|---|---|---|---|
| **signal** | +0.0522 | 0.152 | 2.43 | 58% | +0.0219 | 0.092 | 0.64 | 53% | **+0.0470** | 2.48 |
| inverse_vol (gate baseline) | +0.0227 | 0.070 | 1.12 | 53% | -0.0179 | -0.062 | -0.40 | 53% | **+0.0000** | 0.00 |
| momentum_12_1 (gate baseline) | +0.0522 | 0.152 | 2.43 | 58% | +0.0219 | 0.092 | 0.64 | 53% | **+0.0400** | 2.56 |
| reversal_1m (display baseline) | +0.0001 | 0.000 | 0.00 | 49% | -0.0138 | -0.052 | -0.40 | 50% | **-0.0018** | -0.16 |
| ts_momentum (display baseline) | +0.0456 | 0.168 | 2.50 | 58% | +0.0235 | 0.111 | 0.78 | 50% | **+0.0436** | 3.43 |

Red flags (display only, no gate; copy onto the IDEAS card):

- <span style="color:red">**ts_momentum beats the signal on validation (+0.0235 vs +0.0219)**</span>

## Hypothesis

12-1 momentum across 77 equity ETFs, held only while the momentum spread of the past 21 sessions is positive (top third by the score of 21 sessions before, minus the bottom third); no score for any fund otherwise. Read every five sessions.

## Thesis

<!-- thesis: fa5a52280961 -->

**Economic rationale.** Investors react slowly to news about a basket of shares and then chase what has done well, so last year's winners keep winning, but in streaks. While they have just beaten the losers the chasing money is still arriving; after a losing month leadership is often turning. Holding the rank only in the first state keeps the streaks and drops the turns.

**What it earns — Mispricing.** Basket momentum from under-reaction and performance chasing, held only while it has just been working: holders who take profit on winners and buy laggards while the trend still runs under-price the winners.

**When it fails.**

- In choppy markets the spread's sign flips at random and the gate only adds turnover and idle weeks — proxy `high_vol`
- After a bear market the rank holds defensive funds into the rebound, and one good month for them switches the book on just before the next turn — proxy `equity_bear`
- Factor momentum has been public since 2019 and is traded by factor-timing funds — proxy `post_2021`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `xsmom_12_1_after_gain` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 21d / 5d |
| universe | SPY, IWM, QUAL, USMV, IWD, IWN, IWO, IJH, RSP, MTUM, SCHD, XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, IYR, VOX, SMH, IGV, FDN, CIBR, SKYY, KBE, KRE, KIE, XBI, IHI, XHB, XRT, ITA, IYT, XOP, OIH, AMLP, XME, EEM, EWJ, INDA, FXI, EWT, EWY, EWA, EWH, EWS, AAXJ, VNM, KSA, EIDO, EFA, VGK, EWU, EWG, EWQ, EWL, EWI, EWP, EZA, EWC, EWZ, EWW, ILF, MOO, KWEB, GDX, GDXJ, SILJ, COPX, URA, ICLN, LIT, IGF, BOTZ |
| inputs | etf_bars: SPY, IWM, QUAL, USMV, IWD, IWN, IWO, IJH, RSP, MTUM, SCHD, XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, IYR, VOX, SMH, IGV, FDN, CIBR, SKYY, KBE, KRE, KIE, XBI, IHI, XHB, XRT, ITA, IYT, XOP, OIH, AMLP, XME, EEM, EWJ, INDA, FXI, EWT, EWY, EWA, EWH, EWS, AAXJ, VNM, KSA, EIDO, EFA, VGK, EWU, EWG, EWQ, EWL, EWI, EWP, EZA, EWC, EWZ, EWW, ILF, MOO, KWEB, GDX, GDXJ, SILJ, COPX, URA, ICLN, LIT, IGF, BOTZ; fred: DTB3 |
| n_trials (declared) | 14 |
| sample | 2001-02-02 → 2025-09-30 (77 instruments) |
| spec hash | `5841d4e5e602` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `xs_momentum`) | 0.026 | ≤ 0.067 | yes |
| beats every baseline | failed: none | equal_weight, inverse_vol, momentum_12_1 | yes |
| IC half-life | 18.5 days | ≥ 5 days | yes |
| baseline rule | see Baselines | IC above each baseline's and spanning α t > 0 against each | — |
| non-overlapping t | 2.84 | ≥ 1.282 | yes |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.047 | 2.68 | 0.004 | 2.84 | 57.23% | 3467 |

Incremental rank_ic after removing the baselines: -0.005 (t -0.81). Joint spanning α of the signal book vs the baselines: 0.17% per year, t 0.33.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.022 | 4.41 | 4.60 |
| 5d | 0.036 | 3.23 | 3.31 |
| 21d | 0.047 | 2.68 | 2.84 |
| 63d | 0.043 | 1.34 | 1.93 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | 0.000 | 1.26 | yes |
| momentum_12_1 | 0.040 | 0.30 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.057 | 1.92 | 1734 |
| second_half | 0.038 | 1.57 | 1733 |
| high_vol | -0.006 | -0.21 | 1273 |
| low_vol | 0.078 | 3.33 | 2194 |

## Books

Traded at the next open, per ETF, 3-14 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 0.89% | 4.40% | 0.20 |
| equal weight, same gate | 2.24% | 11.53% | 0.19 |
| top_25 (net) | 3.44% | 15.11% | 0.23 |
| top_25 minus equal weight, same gate | 1.21% | 4.80% | 0.25 |

The equal weight above is switched off by the same gate. The 77 funds held at equal weight all the time have a Sharpe of 0.46 above cash (backtest page); top_25 has 0.23.

While the gate is off, the books are not empty, because the no-trade band sells each fund only to the edge of the band. The backtest page of this card (2026-12-23) found that on the days the gate is off the long-short book and the long-only top-third book are still invested, each with 23% of gross on average.

- **No-trade band**: 0.25 of an equal slot (median 0.35% of the book over 72 instruments), on every costed book; a holding outside it trades to the band's edge; books start flat. Annual one-way turnover of the signal book 9.1× banded against 15.7× at the target.
- **Cost**: each ETF's measured one-way cost, per ETF, 3-14 bp (half the spread + IBKR tiered fees at 1,299 USD an order: design capital 100,000 over the spec's 77 instruments (G70's order size rule); floor 2 bp, 0 ETFs on it; table `etf_screen_costs_20261207.csv`). Every ETF is in the table.

**Net at 2× the charged cost (per ETF, 6-27 bp), shown, not gated**

| Book | 1× Sharpe | 2× Sharpe | 2× ann. return |
|---|---|---|---|
| signal (net) | 0.20 | 0.10 | 0.4% |
| top_25 (net) | 0.23 | 0.19 | 2.9% |
| joint spanning α t | 0.33 | -0.30 | -0.2% |

![cumulative](report_assets/cumulative.png)

## Native replay (diagnostic, not part of the verdict)

The PASS replayed on the native event-driven engine at $50,000: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band. The account trades ETFs long-only, so the long-only book is the one it could hold; short legs would go through futures.

| | signal | top_25 |
|---|---|---|
| Sharpe, vectorized (excess) | 0.201 | 0.228 |
| Sharpe, native (excess) | 0.049 | 0.039 |
| tracking error vs vectorized (monthly, ann.) | 1.56% | 4.06% |
| orders per year | 646.6 | 370.4 |
| commission, bps of NAV per year | 49.1 | 44.4 |
| mean cash weight | 99.70% | 46.05% |
| mean short weight (not tradable in ETFs) | 25.11% | 0.00% |
| max drawdown (above cash) | -19.65% | -56.84% |
| max drawdown (total return, cash included) | -18.72% | -50.12% |

![native](report_assets/native.png)

## Signal construction

![scores](report_assets/scores.png)

![feature_momentum_12_1](report_assets/feature_momentum_12_1.png)

![feature_winners_minus_losers](report_assets/feature_winners_minus_losers.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/momentum_after_gain_xs_idea070/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/momentum_after_gain_xs_idea070/signal.yaml
```
