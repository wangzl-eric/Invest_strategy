# The candidate book: a spec that could be frozen

<!-- 2026-12-15: created by researcher base-book-components (lead goal G137). Training years only, to 2021-12-31. -->

*Not registered, not reviewed, no trial. The one run on 2022 to September 2025 needs the owner's word and a slot.
Plan: [eda_plan.md](eda_plan.md), section 5D, committed before any run. Results: [eda.md](eda.md), page in Chinese:
[2026-12-15_IDEA-095_多放股票急跌止损_数据探索.html](2026-12-15_IDEA-095_多放股票急跌止损_数据探索.html). Code: [books.py](books.py), `candidate_stage`.*

## Thesis

**What it earns: a risk premium, in several parts.** Holders of stocks, long Treasuries, credit and commodities are paid for
losses that come at bad times: in the tenth of months when credit did worst, the five stock ETFs lost 5.3% on average against
a gain of 0.6% in any month. Those who cannot sit through such months pay the holder. The book holds all of these premia at
once, so that one bad time does not hit everything. The trend score earns nothing by itself. It sells what has been falling
for months and gives up part of the rebound: insurance, paid for in sharp turns.

| When it fails | Proxy in `regimes.py` | In the training years |
|---|---|---|
| A bear market in stocks that drags credit and commodities with it | `equity_bear` | 2007-10 to 2009-03 at 10% volatility: candidate +4.7%, recorded book +17.7%, 60/40 -29.0% |
| The market turns within days and the score is still out | `bear_rebound` | 129 days, a year over cash at 10% volatility: candidate -2.6%, 60/40 +17.9% |
| Stocks and bonds fall together | `stock_bond_corr_positive` | 505 days: candidate -5.1% a year over cash, +7.9% on the other days; correlation of the stock sleeve with the rest +0.24 against -0.02 |
| A one-day shock out of a calm market, before any slow signal moves | `low_vol` | third-worst fall: 9.4% in nine sessions from 2018-01-26 |
| Credit breaks without the VIX curve turning over first | not measurable: no proxy reads the cause | on the recorded book the line added 1.3% a year from 2011 on, 0.4% without 2020 |

## The rule

Every month-end close *s*, filled at the next open. SGOV or BIL holds what is not invested.

1. **The rest** (SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG): the recorded book's own targets, from
   the allocator as it is: one over 63-session volatility inside a sleeve, equal risk across the five sleeves on a
   252-session Ledoit-Wolf covariance, 10% volatility target, at most 1.5 times the capital, 25% per ETF. Each times its
   **trend score** $g_{i,s}\in[0,1]$.
2. **Stocks** (SPY, IWM, EFA, EEM, EWJ): $0.2427 \times$ one over 63-session volatility, scaled to sum to one. Multiplied
   by the factor, at most 1, that holds stocks to **40% of the risk** of the book before the score (252 sessions). Then each
   times its trend score. On average this leaves 10% of value next to the rest at the recorded size.
3. **Size:** both times $K = 3.66$, the constant that gave 10% volatility over the training years.
4. **Limits, applied after the score:** at most 25% of capital in one ETF, then at most 1.5 times the capital in all ETFs
   together, cut in proportion. What is cut stays in cash.
5. **VIX line,** read every close: when VIX over VIX3M reaches 1.10 within ten sessions of its first close at 1 or above,
   sell LQD, HYG and EMB for 20 sessions and hold IEF of the same 63-session volatility instead.
6. **Drawdown limits,** read every close: half the book 10% under its high, none at 20%, with the recorded rules for
   coming back.

Costs as in the recorded review: IBKR Tiered on $100,000, 5 bp a side, 1.5% a year over bills on borrowed money.

**What changes against the recorded book.** Only steps 3 to 5. The recorded book applied the 1.5 times limit *before* the
trend score cut the positions, so it held 49% of its capital on average and ran at 2.6% volatility. Applied after the cut, the
same limits allow 115% and 6.9%.

## Where every parameter comes from

| Parameter | Value | Source | Seen these years before? |
|---|---|---|---|
| ETFs, sleeves, 63 and 252 sessions, trend score's speeds, cap at 2 | as recorded | `rp_trend_book_v1`, fixed 2026-11-04 | yes, the recorded run read them |
| 25% per ETF, 1.5 times the capital, 40% of the risk, -10% and -20% | in force | `factory_config.yaml`, owner | no fit |
| Volatility aimed at | 10% | `factory_config.yaml`, owner | no fit |
| Stocks, average weight after the score | 10% of value before step 3 | **fitted**: best of 10, 20 and 40% by the rule of the plan | picked in 16 of 16 leave-one-year-out rounds |
| Sizing by volatility | none | default of the plan, kept | kept in 15 of 16 |
| Trend score on stocks too | yes | **fitted**: better with and without the two crises | 9 of 16; the other seven say "only the rest" |
| VIX line | 1.10, ten and twenty sessions | on or off **fitted**; the line itself comes from studies of these same years (2026-10-18, PR 310) | on in 16 of 16, but **in sample whatever is left out** |
| $K$ | 3.66 | **fitted**: one number | 3.17 to 3.97 when a year is left out |
| 0.2427 | 10% over the score's average, 0.412 | arithmetic on the training years | not refitted by year |

**Variants tried to get here: 92 books.** The plan's 54 and the rest alone, 20 ways of sizing with their fixed row, 10 runs of
the pick at its real size, and after the results 3 steps and 3 hindsight sleeves. The [log](sandbox_log.jsonl) holds them all
among its 207 lines; the other 115 are the volatility race (87) and the small reads on USO, ES, SPY alone and the sleeve.

## Numbers, September 2005 to 2021

Over cash, after costs, at the book's real size with every limit on.

| | Sharpe | a year over cash | volatility | deepest fall | Calmar | worst month | beta to SPY |
|---|---|---|---|---|---|---|---|
| **candidate, in sample** | 0.63 | 4.41% | 6.95% | -12.4% | 0.36 | -4.6% | 0.09 |
| **candidate, picked again without each year** | 0.58 | 4.04% | 6.93% | -18.5% | 0.22 | -6.2% | 0.18 |
| recorded book | 0.60 | 1.55% | 2.59% | -7.3% | 0.21 | -1.7% | 0.02 |
| 60/40 | 0.73 | 7.97% | 10.91% | -31.5% | 0.25 | -9.9% | 0.55 |
| SPY | 0.56 | 11.00% | 19.54% | -55.4% | 0.20 | -16.7% | 1.00 |

At the same 10% volatility the deepest falls are 17.8% (26.0% picked again), 25.9%, 29.1% and 31.4%. Against 60/40 the Sharpe
ratio is lower by 0.10 (95% range -0.59 to +0.36) in sample and by 0.15 (-0.53 to +0.20) picked again.

Costs twice as high leave a Sharpe ratio of 0.57, three times 0.50. The chance that the in-sample 0.63 is more than luck is
**52%** once the 54 tries are counted (deflated Sharpe ratio; 99% if it had been the only book tried).

**It does not reach 10% volatility.** With every limit on it stops at 6.9%. Going further means changing a limit, which is the
owner's decision.

## A simpler book does better in these years

The recorded weights, sized after the score in the same way, with the VIX line and **no extra stocks**: Sharpe 0.75, 5.0% a
year over cash, 6.7% volatility, deepest fall 9.7%, Calmar 0.52. It was not in the grid, so the plan's rule could not pick it.
It was read after the results and is no candidate here. Adding the stocks lowered its Sharpe ratio by 0.11 (95% range -0.23 to
-0.00) and deepened its fall by 2.7 points (-5.1 to +0.6). Against 60/40 at the same volatility its Sharpe ratio is +0.01 higher
(-0.50 to +0.47).

## Written prior for 2022 to September 2025

Written 2026-12-15, before anything from 2022 on was read for this book. 45 months.

- **True Sharpe ratio:** 0.58 with a standard error of 0.25, the value picked again without each year.
- **What a review asks:** a Sharpe ratio above the bar that the number of tests sets, and alpha over SPY and an
  equal-weight book with t of 1.96 or more.

| Tests counted | Bar, evidence tier "documented" | Chance to pass | Bar, tier "novel" | Chance to pass |
|---|---|---|---|---|
| 1 | 0.66 | 15% | 0.85 | 14% |
| 14 (the base book's 13 and this one) | 1.43 | **5%** | 1.85 | **1%** |
| 29 (with the 16 variants of G120) | 1.61 | 3% | 2.02 | 1% |

- **Chance to beat 60/40** at the same volatility in those months: 36%. The two Sharpe ratios differ by chance by 0.47 over
  45 months, so the run cannot tell them apart either way.
- **Power:** a true Sharpe ratio of 0.58 needs about 23 years to show at t = 1.96 four times in five. There are under four.
- **Not fresh.** The recorded book's review ran to 2025-03-25 and the team has read it. These years are the holdout on paper,
  not new evidence about this family of books.

The line for spending a trial is 10% (DX130). At the count in force the candidate is under it.
