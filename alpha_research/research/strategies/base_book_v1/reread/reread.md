# Re-read of a recorded run: rp_trend_book_v1 against 60/40

Lead goal G101 (theme base-book, DX107). **Every number below is a re-read of a recorded run**: the saved
daily returns of pool runs `d8cba4eb` (spec v1, gross 1.5, the primary) and `cc1feaca` (spec v2, gross 1.0),
the executable replay at USD 100,000, net of costs. 60/40 = SPY 0.6 / IEF 0.4 rebalanced at each month's first
session, from the lake's total-return closes, no costs. Cash = DTB3 (PIT) as a daily rate. Scaling a series by
k means cash + k x (return - cash): leverage financed, or idle money parked, at the T-bill rate. No new trial;
replay with `python reread_rp_trend_book.py --runs-dir <data/backtest_runs>`.

Window 2005-09-01 to 2025-03-25 (4921 sessions).

## 1. At the recorded scale

| | book v1 (gross 1.5) | book v2 (gross 1.0) | 60/40 |
|---|---|---|---|
| volatility | 2.5% | 1.8% | 10.8% |
| Sharpe (excess of cash) | 0.52 | 0.48 | 0.60 |
| excess return a year | 1.3% | 0.8% | 6.5% |
| CAGR | 2.9% | 2.4% | 7.8% |
| max drawdown | -7.0% | -5.0% | -32.6% |
| Calmar (CAGR / max drawdown) | 0.41 | 0.49 | 0.24 |
| Calmar on excess return | 0.18 | 0.17 | 0.20 |
| skew, daily | -0.44 | -0.30 | -0.14 |
| skew, monthly | +0.24 | +0.38 | -0.61 |
| worst month | -1.7% | -1.1% | -10.3% |
| SPY beta (daily, excess) | 0.02 | 0.01 | 0.54 |

Book v1 scaled to the 60/40's volatility (k = 4.33): excess return 5.6% a year,
max drawdown -27.6%, Calmar on excess 0.20 (60/40: 6.5%, -32.6%, 0.20).

Sharpe of book v1 minus 60/40: -0.08. Its standard error is 0.28 by Memmel (2003) on daily
excess returns (correlation 0.25), t -0.30; 0.25 on monthly returns (t -0.34); 0.23 over 10,000 stationary-bootstrap
paths (mean block 63 sessions). A difference would need to be about 0.55 to show at t = 2 in this window.

## 2. Scaled to the owner's drawdown line (DX108: 10%; margins 0, 20 and 33%)

| max drawdown held to | book v1: k · vol · excess · CAGR | book v2: k · vol · excess · CAGR | 60/40: k · vol · excess · CAGR |
|---|---|---|---|
| 10.0% | 1.44 · 3.6% · 1.86% · 3.43% | 2.03 · 3.6% · 1.72% · 3.28% | 0.30 · 3.2% · 1.95% · 3.54% |
| 8.0% | 1.14 · 2.8% · 1.47% · 3.06% | 1.61 · 2.9% · 1.36% · 2.94% | 0.24 · 2.6% · 1.58% · 3.17% |
| 6.7% | 0.95 · 2.4% · 1.23% · 2.82% | 1.34 · 2.4% · 1.13% · 2.72% | 0.21 · 2.2% · 1.33% · 2.93% |

Cash alone compounded at 1.59% a year over the window.

## 3. Crash legs: every SPY drawdown of 10% or more, peak to trough

| SPY peak | trough | SPY | 60/40 | book v1 | book v2 | 60/40 at the 10% line | book v1 at the 10% line |
|---|---|---|---|---|---|---|---|
| 2007-10-09 | 2009-03-09 | -55.2% | -32.6% | 6.0% | 5.6% | -9.3% | 7.7% |
| 2015-07-20 | 2016-02-11 | -13.0% | -5.0% | -0.3% | -0.5% | -1.4% | -0.5% |
| 2018-01-26 | 2018-02-08 | -10.1% | -6.6% | -2.4% | -1.6% | -2.0% | -3.5% |
| 2018-09-20 | 2018-12-24 | -19.3% | -10.5% | -0.2% | 0.2% | -2.9% | -0.5% |
| 2020-02-19 | 2020-03-23 | -33.7% | -18.9% | -2.7% | -1.6% | -5.9% | -4.0% |
| 2022-01-03 | 2022-10-12 | -24.5% | -20.8% | 0.3% | 0.3% | -5.9% | -0.1% |
| 2025-02-19 | 2025-03-13 | -10.0% | -5.2% | -0.4% | -0.1% | -1.4% | -0.6% |

The 60/40's worst 24 months (its worst decile): 60/40 mean -4.71%, book v1 mean -0.26%, book v2 -0.11% (recorded scale).

## 4. The target-volatility rule, applied to the recorded returns (illustration only)

rho = max drawdown / volatility. The rule (proposal section 5) takes the 95th percentile of rho over a history
as long as this one, from two estimates, and uses the larger: a stationary block bootstrap of the series' own
days (mean block 63 sessions, 10,000 paths, seed 20261212) and a normal random walk at the series' Sharpe.
Target volatility = 10% / rho.

| | rho, history | bootstrap rho 50 / 80 / 95% | normal walk rho 95% at its Sharpe | rule rho | target vol | margin | excess a year at the target |
|---|---|---|---|---|---|---|---|
| book v1 | 2.81 | 2.81 / 2.81 / 3.20 | 4.55 | 4.55 | 2.20% | 38% | 1.14% |
| book v2 | 2.79 | 2.79 / 2.79 / 3.12 | 4.78 | 4.78 | 2.09% | 42% | 0.99% |
| 60/40 | 3.07 | 2.38 / 2.90 / 3.62 | 4.22 | 4.22 | 2.37% | 27% | 1.43% |

Normal-walk reference, rho at the 50 / 80 / 95% levels over the same length of history: Sharpe 0.3: 3.25 / 4.39 / 5.87; Sharpe 0.5: 2.69 / 3.53 / 4.63; Sharpe 0.7: 2.33 / 2.97 / 3.82; Sharpe 1.0: 1.94 / 2.41 / 3.04.

![book v1 and 60/40 at the 10% line](reread.png)

Shaded in the figure: the recorded review's walk-forward out-of-sample segments (expanding_oos, 2013-06-28 to 2025-03-24, 6 segments, mean segment Sharpe 0.25: 0.02, 0.32, 0.22, 0.95, -0.14, 0.12); before it, the first training block. The book has no fitted parameters, so 'training' is where the review's expanding window starts, not a period the rule was tuned on.

| part (as recorded, not scaled) | book Sharpe | 60/40 Sharpe | book vol | book max drawdown | 60/40 max drawdown |
|---|---|---|---|---|---|
| first training block | 0.75 | 0.44 | 2.7% | -2.7% | -32.6% |
| walk-forward out of sample | 0.34 | 0.74 | 2.3% | -7.0% | -21.3% |
