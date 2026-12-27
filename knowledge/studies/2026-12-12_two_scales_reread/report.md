# Recorded strategies on the owner's two scales

*G109, corrected the same evening (G113) · 2026-12-12 · IDEA-086 added and two rows corrected 2026-12-13 · the dollar-trend row corrected 2026-12-27 (G302) · researcher afml-etf-meta · saved daily returns read again: no new backtest, no model re-run, no trial*

## Conclusion

**Sized so that each one's worst fall is exactly 10%, none of the recorded books earns more than a plain 60/40 held over the same days.** That covers 36 curves: every rule-based and machine-learning book that saved daily returns.

- **Closest: the base book, +1.8% a year over T-bills, against +1.9% for the 60/40 and +1.7% for SPY.** It holds five groups of ETFs at equal risk and keeps an ETF only while that ETF's own price trend is up.
- **That is a tie, not a loss.** Its Sharpe ratio is 0.08 below the 60/40's. Redrawing the months at random puts that gap anywhere from −0.53 to +0.36.
- **Every machine-learning book earns less than half of what the 60/40 earns at the same worst fall.** Ten of the 25 earn less than T-bills.

**One recorded test does end ahead of the 60/40: the trend gate on its stock part (IDEA-086), +2.8% a year against +2.1%.** That is not a win:

- It failed its own test on 2026-12-12 (adjusted p 0.154, at most 0.067 asked). The test asked whether it loses less in the worst months.
- Its Sharpe ratio is the 60/40's: 0.68 against 0.67. The lead comes from a shallower worst fall, not from earning more for its risk.
- Since 2022 it has done worse than the 60/40: Sharpe −0.04 against 0.21.

## When each number was made

Nothing was run today except the sizing (k) and the 60/40 and SPY lines. Every strategy return comes from the older run in its row. Dates are Singapore time.

<!-- BEGIN sources -->

| What | Run id, or study folder and commit | Kind | Run made on | Days read here | Net of, and when it trades |
|---|---|---|---|---|---|
| Base book: risk parity with a trend gate | pool runs `d8cba4eb`, `cc1feaca` | re-read of a recorded review run | 2026-11-04 | 2005-09-01 to 2025-03-25 | IBKR Tiered fees + 5 bp; trades monthly, at the next open |
| Sector rotation by momentum | pool run `dbc75d7c` | re-read of a recorded review run | 2026-11-07 | 2012-08-01 to 2025-03-25 | 5 bp; trades monthly, at the same close |
| Weekly reversal, on only when VIX is high | review run `20d2ae78` | re-read of a recorded review run | 2026-11-07 | 2002-08-02 to 2025-03-25 | 8 bp; trades weekly, at the next open |
| ML daily timing of 104 ETFs (G41) | `2026-12-03_eda_etf_daily_timing/real_curve`, commit `c61a401` | re-read of a study run, not a trial | 2026-12-03 | 2012-01-04 to 2021-12-31 | IBKR Tiered fees, no slippage; trades daily, at the next open |
| 50/200-day trend rule and ML on top (G49) | `2026-12-04_afml_walkthrough/deliverable/trend`, commit `6ecf7d0` | re-read of a study run, not a trial | 2026-12-04 | 2006-01-04 to 2025-09-30 | IBKR Tiered fees + 5 bp, 0.5% a year to short; trades on events, at the same close |
| Bollinger reversion rule and ML on top (G49) | `2026-12-04_afml_walkthrough/deliverable/reversion`, commit `6ecf7d0` | re-read of a study run, not a trial | 2026-12-04 | 2006-01-04 to 2025-09-30 | IBKR Tiered fees + 5 bp, 0.5% a year to short; trades on events, at the same close |
| 50/200-day trend rule, ML with more features (G52) | `2026-12-04_afml_features/deliverable/trend`, commit `7186e9b` | re-read of a study run, not a trial | 2026-12-04 | 2006-01-04 to 2025-09-30 | IBKR Tiered fees + 5 bp, 0.5% a year to short; trades on events, at the same close |
| 12-month trend rule, ML with more features (G52) | `2026-12-04_afml_features/deliverable/tsmom`, commit `7186e9b` | re-read of a study run, not a trial | 2026-12-04 | 2006-01-04 to 2025-09-30 | IBKR Tiered fees + 5 bp, 0.5% a year to short; trades on events, at the same close |
| ML picks the direction, trained on return over cash (G55) | `2026-12-04_afml_two_model`, files `g55/l_cash`, commit `85073b4` | re-read of a study run, not a trial | 2026-12-06 | 2006-01-04 to 2021-12-31 | IBKR Tiered fees + 5 bp, 0.5% a year to short; trades weekly, at the same close |
| ML picks the direction, trained on return over own drift (G55) | `2026-12-04_afml_two_model`, files `g55/l_drift`, commit `85073b4` | re-read of a study run, not a trial | 2026-12-06 | 2006-01-04 to 2021-12-31 | IBKR Tiered fees + 5 bp, 0.5% a year to short; trades weekly, at the same close |
| 29 recorded screens and condition tests | spec hash of each in their tables below | re-read of recorded tests | 2026-10-24 to 2026-12-12, date of each in their tables | to 2025-09-30 at the latest | screens: 5 bp (the auction test: each ETF's measured cost); gates: IBKR Tiered fees + 5 bp; all trade at the next open |
| 60/40 and SPY | the lake's daily prices with dividends | built for this page | 2026-12-12 | the same days as each book | 60/40: 5 bp on each month-end trade; SPY: no cost |

<!-- END sources -->

Assumptions behind every chart and table:

- **Books:** net of the costs in the last column. Weights use data up to that day's close. "At the same close" means the trade is filled at that very close, which flatters a book a little.
- **60/40:** 60% SPY and 40% IEF with dividends, reset at each month's last close. It pays 5 bp a trade, about 0.01% a year; order fees would add about as much at $100k and are left out.
- **SPY:** bought and held, with dividends, no cost.
- **Borrowing** is charged at the T-bill rate. A real margin loan costs more, so a book with k above 1 looks a little better here than it would be.
- **Training and validation** split at 2021-12-31. The team set that split on 2026-12-01, after the runs in the first three rows, so the years after it are not a clean test for those three.

## Key evidence

**10% max drawdown scale.** Return a year over T-bills, each book against the 60/40 and SPY on its own days:

| Book | It | 60/40 | SPY |
|---|---|---|---|
| Base book: risk parity with a trend gate | +1.8% | +1.9% | +1.7% |
| Sector rotation by momentum | +3.1% | +3.6% | +3.6% |
| Weekly reversal, on only when VIX is high | −0.7% | +2.0% | +1.8% |
| ML timing 104 ETFs daily (G41) | +1.7% | +5.3% | +4.3% |
| ML book closest to its 60/40: Bollinger reversion with a logistic gate (G49) | +1.0% | +2.1% | +1.8% |
| ML picks the direction (G55, eight books) | −0.4% to −1.0% | +2.4% | +1.9% |

Read across a row, never down a column. The same 60/40 earns +1.9% in a window that holds 2008 and +5.3% in 2012–2021, so the dates set the bar.

## What we learned

1. **The base book is a different path, not a higher return.**
   - In the 2008 bear market (2008-05-19 to 2009-03-09), at this size, it lost 1.1% while the 60/40 lost 10%.
   - Its own 10% fall took eight sessions, 9 to 18 March 2020. Before and after that stretch it never fell more than 4.0%.
   - So one fast crash decides how much of it can be held.
2. **An ML gate makes a weak rule less weak, not good.** On the two trend rules the gates lift the return from about zero to between +0.2% and +0.9% a year. They do it mostly by dropping short trades, so the book ends up holding stocks: SPY beta goes from −0.11 to between 0.13 and 0.26, and for the 12-month rule from −0.24 to between 0.13 and 0.19. A 60/40 gives you that exposure without a model.
3. **Letting the model pick the direction was worse than a one-line rule.** All eight G55 books lose against T-bills. The 12-month trend rule beside them makes +0.1%.
4. **No single signal carries a portfolio.** Of the 22 recorded screens the best at this scale is duration carry on each Treasury ETF, +1.0% against +2.0%. (Until 2026-12-27 this said the dollar trend, +1.2%; that book read the dollar index before its release and makes +0.6% with the right dates.) Of the seven gates on this page, two keep up with the 60/40. The stock-bond correlation gate ends level with it (+2.0% each) and does no better than the same book without its gate (+2.1%). The trend gate on the stock part (IDEA-086) ends ahead, +2.8% against +2.2% without the gate, and did not pass its test.

What I would not repeat: another direction model on the same daily price features, and any ranking of strategies measured over different dates.

## Other patterns seen in the data (observed, not tested)

- Since 2022 (to 2025-03) neither the base book nor the 60/40 has earned more than T-bills: Sharpe −0.12 and 0.00. Sector rotation's is 0.33.
- The Bollinger reversion rule is the one place where ML helps without adding stock exposure: SPY beta is 0.13 for the rule and 0.12 with the logistic gate. The gate helps on both sides of the split: Sharpe goes from 0.00 to 0.30 up to 2021, and from 0.07 to 0.29 after. The run read both sides at once, so this is a hint, not a test.
- The base book moves only loosely with the 60/40: correlation 0.25 by day, 0.38 by month. A mix of the two might be steadier than either. It is not computed here, because that would be a new backtest.

## What next

- **No episode review on this page yet** (the three worst stretches of each book, day by day). The base book's is already assigned (G114, on PR 272). For the others the lead decides which books are worth it.
- G59 and G63 saved no daily strategy returns, only scores, calendars and event lists. A curve for them needs a new run.
- **No common window yet.** Each book is read on its own dates. All ten groups overlap only from 2012-08 to 2021-12, which leaves out the bear markets of 2008 and 2022, so that window would favour anything that holds stocks.

## What each book is

**Base book** (`rp_trend_book_v1`, a candidate; no paper trading yet, DX12). 18 ETFs in five groups: equities, Treasuries, inflation-linked bonds, credit, commodities.

- Inside a group: $w_i \propto 1/\sigma_{i}$, with $\sigma_i$ the 63-day volatility. Across groups: equal risk, on a 252-day shrunk covariance.
- Size: aimed at 10% volatility, total weight at most 1.5 (or 1.0 in the second run), at most 25% in one ETF.
- Trend gate: $g_i = \min(\max(z_i, 0), 2)/2$, where $z_i$ averages moving-average and breakout trend scores. The book holds $g_i w_i$; the rest goes to T-bill ETFs.
- It halves at a 10% drawdown and goes flat at 20%. Weights reset monthly.
- Intuition: own five premia in equal doses, and step out of whatever has been falling for months. A slow bear market gives the gate time; a crash inside one month does not.

**Sector rotation** (`sector_rotation_v1`, retired 2026-10-02). US sector ETFs, always fully invested.

- $w_i \propto 1 + 0.6 \alpha_i$ with $\alpha_i = 0.5 z(\text{6-month return, skipping the last month}) + 0.3 \text{ macro tilt}_i + 0.2 z(\text{3-month return})$, at most 20% a sector.
- Intuition: leading sectors tend to keep leading for some months. It is nearly the stock market itself (SPY beta 0.93), so it falls with it.

**Weekly reversal** (`vol_conditioned_reversal_v1`, rejected in June). US sector ETFs, long and short in equal amounts.

- $w_i \propto -z(\text{5-day return}_i)$, total weight 1, at most 20% each, and only while VIX is above its 60-day median.
- Intuition: buy last week's losers and sell its winners, and be paid for supplying liquidity when it is scarce. Here the payment did not cover the losses.

**ML daily timing (G41).** 104 ETFs, long or out.

- $p$ = a boosted-tree model's probability that the ETF beats T-bills over the next 10 sessions. Weight $= \min(1, \sigma_0/\hat\sigma)/N$ if $p > 0.5$, else 0; $\hat\sigma$ is the predicted volatility and $\sigma_0$ the ETF's usual one.
- "Same ETFs held" keeps every ETF at the model book's own average weight. It asks whether the timing adds anything. It does not.

**Trend and reversion rules with an ML gate (G49, G52).** 104 ETFs, long and short. A trade opens only after a move of three daily volatilities. It closes at a gain or loss of $\sigma\sqrt{H}$ ($\sigma$ the daily volatility), or after $H$ days.

- 50/200-day trend: side $= \mathrm{sign}(SMA_{50} - SMA_{200})$, $H = 21$.
- 12-month trend: side = the sign of the past year's return over T-bills, $H = 21$.
- Bollinger reversion: short when the price is two standard deviations above its 20-day average, long when it is two below, $H = 5$.
- Each ETF gets $1/N$ of the capital times the average side of its open trades.
- ML gate: a second model gives $p$, the probability that the trade makes money; keep it if $p > 0.5$. ML bet size: scale the trade by $2\Phi\left(\frac{p-0.5}{\sqrt{p(1-p)}}\right) - 1$, zero below 0.5. A $p$ of 0.6 gives a size of 0.16.
- "Logistic" is a straight-line model, "trees" a boosted-tree model. G52 adds features (breaks in the price path, strength against similar ETFs) and fits long and short trades apart; "old features" keeps G49's seven.
- Intuition: the rule finds the trades and the model skips the ones that look like past losers.

**ML picks the direction (G55).** 104 ETFs, long and short, traded weekly.

- A model predicts which comes first within 21 days: a gain of $\sigma\sqrt{21}$, a loss of $\sigma\sqrt{21}$, or neither. Side $= \mathrm{sign}(P(\text{gain}) - P(\text{loss}))$; weights $\propto 1/\sigma_i$, total at most 1.
- "+ size" adds a second model that sizes each bet with the formula above. The two blocks differ in what a gain is measured against: T-bills, or the ETF's own average drift.
- The 12-month trend rule beside them is a yardstick; the models do not gate it.

## 10% max drawdown scale

![10% max drawdown scale: growth of 1 and fall from the peak for every book, with the 60/40 and SPY on the same days](scale_10pct_max_drawdown.png)

**Table for the chart above: 10% max drawdown scale.** Excess is the return a year over T-bills. Peak gross is k times the largest total weight the book ever held; above 1 it borrows. An ordinary US margin account allows about 2 (the owner's terms were not checked).

<!-- BEGIN dd10 -->

| Book | k | Peak gross | Excess a year | 60/40, same days | SPY, same days | Its 10% fall |
|---|---|---|---|---|---|---|
| **Base book: risk parity with a trend gate**<br>2005-09 to 2025-03 | | | | k 0.30 | k 0.17 | |
| gross cap 1.5 (run d8cba4eb) | 1.44 | 1.53 | +1.8% | +1.9% | +1.7% | 2020-03-06 to 2020-03-18 |
| gross cap 1.0 (run cc1feaca) | 2.03 | 1.69 | +1.7% | +1.9% | +1.7% | 2020-03-06 to 2020-03-18 |
| **Sector rotation by momentum**<br>2012-08 to 2025-03 | | | | k 0.48 | k 0.27 | |
| the strategy (run dbc75d7c) | 0.26 | 0.26 | +3.1% | +3.6% | +3.6% | 2020-02-19 to 2020-03-23 |
| **Weekly reversal, on only when VIX is high**<br>2002-08 to 2025-03 | | | | k 0.30 | k 0.17 | |
| the strategy (run 20d2ae78) | 0.52 | 0.52 | −0.7% | +2.0% | +1.8% | 2009-10-08 to 2018-04-02 |
| **ML daily timing of 104 ETFs (G41)**<br>2012-01 to 2021-12 | | | | k 0.51 | k 0.27 | |
| same ETFs held, no ML | 0.34 | 0.28 | +2.4% | +5.3% | +4.3% | 2020-02-19 to 2020-03-23 |
| ML timing | 0.45 | 0.45 | +1.7% | +5.3% | +4.3% | 2014-08-29 to 2016-01-20 |
| **50/200-day trend rule and ML on top (G49)**<br>2006-01 to 2025-09 | | | | k 0.30 | k 0.17 | |
| the rule, no ML | 0.27 | 0.27 | +0.2% | +2.1% | +1.8% | 2008-11-20 to 2009-06-02 |
| ML gate, logistic | 0.37 | 0.37 | +0.2% | +2.1% | +1.8% | 2009-03-09 to 2009-06-12 |
| ML gate, trees | 0.43 | 0.43 | +0.6% | +2.1% | +1.8% | 2020-02-19 to 2020-06-08 |
| ML bet size, logistic | 1.25 | 0.28 | −0.9% | +2.1% | +1.8% | 2009-03-09 to 2020-03-23 |
| ML bet size, trees | 1.29 | 0.46 | −0.6% | +2.1% | +1.8% | 2009-03-09 to 2020-03-23 |
| **Bollinger reversion rule and ML on top (G49)**<br>2006-01 to 2025-09 | | | | k 0.30 | k 0.17 | |
| the rule, no ML | 0.64 | 0.59 | 0.0% | +2.1% | +1.8% | 2008-09-30 to 2008-10-10 |
| ML gate, logistic | 0.66 | 0.60 | +1.0% | +2.1% | +1.8% | 2008-09-30 to 2008-10-10 |
| ML gate, trees | 0.69 | 0.62 | +0.8% | +2.1% | +1.8% | 2008-09-30 to 2008-10-10 |
| ML bet size, logistic | 3.15 | 1.16 | +0.7% | +2.1% | +1.8% | 2008-09-30 to 2008-10-10 |
| ML bet size, trees | 1.89 | 0.99 | +0.5% | +2.1% | +1.8% | 2008-09-30 to 2008-10-10 |
| **50/200-day trend rule, ML with more features (G52)**<br>2006-01 to 2025-09 | | | | k 0.30 | k 0.17 | |
| the rule, no ML | 0.27 | 0.27 | +0.2% | +2.1% | +1.8% | 2008-11-20 to 2009-06-02 |
| ML gate, new features, logistic | 0.29 | 0.29 | +0.5% | +2.1% | +1.8% | 2009-03-09 to 2009-06-02 |
| ML gate, new features, trees | 0.38 | 0.38 | +0.9% | +2.1% | +1.8% | 2009-03-09 to 2009-07-08 |
| ML gate, old features, logistic | 0.35 | 0.35 | +0.7% | +2.1% | +1.8% | 2009-03-09 to 2009-06-01 |
| ML gate, old features, trees | 0.39 | 0.38 | +0.9% | +2.1% | +1.8% | 2020-02-19 to 2020-06-08 |
| **12-month trend rule, ML with more features (G52)**<br>2006-01 to 2025-09 | | | | k 0.30 | k 0.17 | |
| the rule, no ML | 0.18 | 0.18 | 0.0% | +2.1% | +1.8% | 2008-11-20 to 2012-03-19 |
| ML gate, new features, logistic | 0.23 | 0.22 | +0.4% | +2.1% | +1.8% | 2009-03-09 to 2010-02-08 |
| ML gate, new features, trees | 0.30 | 0.29 | +0.5% | +2.1% | +1.8% | 2009-03-09 to 2010-02-08 |
| ML gate, old features, logistic | 0.24 | 0.23 | +0.4% | +2.1% | +1.8% | 2009-03-09 to 2010-02-08 |
| ML gate, old features, trees | 0.38 | 0.36 | +0.6% | +2.1% | +1.8% | 2009-03-09 to 2010-02-08 |
| **ML picks the direction, trained on return over cash (G55)**<br>2006-01 to 2021-12 | | | | k 0.30 | k 0.17 | |
| 12-month trend rule, no ML | 0.18 | 0.18 | +0.1% | +2.4% | +1.9% | 2008-11-20 to 2012-03-19 |
| ML direction, logistic | 0.15 | 0.15 | −0.7% | +2.4% | +1.9% | 2007-11-21 to 2018-02-08 |
| ML direction, trees | 0.23 | 0.23 | −0.6% | +2.4% | +1.9% | 2009-03-09 to 2020-10-30 |
| ML direction + size, logistic | 1.14 | 0.59 | −0.4% | +2.4% | +1.9% | 2020-02-19 to 2020-03-23 |
| ML direction + size, trees | 0.76 | 0.53 | −0.5% | +2.4% | +1.9% | 2020-03-04 to 2020-03-23 |
| **ML picks the direction, trained on return over own drift (G55)**<br>2006-01 to 2021-12 | | | | k 0.30 | k 0.17 | |
| 12-month trend rule, no ML | 0.18 | 0.18 | +0.1% | +2.4% | +1.9% | 2008-11-20 to 2012-03-19 |
| ML direction, logistic | 0.14 | 0.14 | −0.7% | +2.4% | +1.9% | 2007-11-21 to 2018-02-08 |
| ML direction, trees | 0.17 | 0.17 | −1.0% | +2.4% | +1.9% | 2009-03-09 to 2020-10-12 |
| ML direction + size, logistic | 1.32 | 0.65 | −0.9% | +2.4% | +1.9% | 2009-06-18 to 2020-03-18 |
| ML direction + size, trees | 0.72 | 0.51 | −1.0% | +2.4% | +1.9% | 2011-10-28 to 2020-03-23 |

<!-- END dd10 -->

## 10% volatility scale

![10% volatility scale: growth of 1 and fall from the peak for every book, with the 60/40 and SPY on the same days](scale_10pct_volatility.png)

**Table for the chart above: 10% volatility scale.** Calmar is the yearly return divided by the worst fall. SPY beta is how much the book moves when SPY moves 1, before any sizing. At this scale the base book would need more than four times its capital at its peak, so the scale is for comparison, not for sizing.

<!-- BEGIN vol10 -->

| Book | Sharpe | Excess a year | Worst fall | Calmar | k | Peak gross | SPY beta |
|---|---|---|---|---|---|---|---|
| **Base book: risk parity with a trend gate**<br>2005-09 to 2025-03 | | | | | | | |
| gross cap 1.5 (run d8cba4eb) | 0.52 | +4.9% | −25.9% | 0.25 | 4.03 | 4.28 | 0.02 |
| gross cap 1.0 (run cc1feaca) | 0.48 | +4.4% | −25.7% | 0.23 | 5.63 | 4.69 | 0.01 |
| *60/40, same days* | 0.60 | +5.7% | −30.5% | 0.24 | 0.93 | 0.93 | 0.54 |
| *SPY, same days* | 0.53 | +4.9% | −31.7% | 0.21 | 0.52 | 0.52 | 1.00 |
| **Sector rotation by momentum**<br>2012-08 to 2025-03 | | | | | | | |
| the strategy (run dbc75d7c) | 0.75 | +7.3% | −23.1% | 0.38 | 0.63 | 0.63 | 0.93 |
| *60/40, same days* | 0.77 | +7.6% | −22.0% | 0.41 | 1.03 | 1.03 | 0.56 |
| *SPY, same days* | 0.79 | +7.8% | −21.4% | 0.43 | 0.60 | 0.60 | 1.00 |
| **Weekly reversal, on only when VIX is high**<br>2002-08 to 2025-03 | | | | | | | |
| the strategy (run 20d2ae78) | −0.30 | −3.5% | −48.7% | −0.04 | 2.30 | 2.30 | 0.05 |
| *60/40, same days* | 0.64 | +6.2% | −31.0% | 0.25 | 0.95 | 0.95 | 0.54 |
| *SPY, same days* | 0.55 | +5.2% | −32.3% | 0.21 | 0.53 | 0.53 | 1.00 |
| **ML daily timing of 104 ETFs (G41)**<br>2012-01 to 2021-12 | | | | | | | |
| same ETFs held, no ML | 0.62 | +5.9% | −24.2% | 0.27 | 0.87 | 0.72 | 0.66 |
| ML timing | 0.43 | +3.9% | −23.0% | 0.20 | 1.09 | 1.09 | 0.48 |
| *60/40, same days* | 1.15 | +11.7% | −21.0% | 0.58 | 1.12 | 1.12 | 0.54 |
| *SPY, same days* | 0.98 | +9.8% | −21.9% | 0.47 | 0.62 | 0.62 | 1.00 |
| **50/200-day trend rule and ML on top (G49)**<br>2006-01 to 2025-09 | | | | | | | |
| the rule, no ML | 0.08 | +0.3% | −30.8% | 0.06 | 0.77 | 0.77 | −0.11 |
| ML gate, logistic | 0.08 | +0.3% | −30.0% | 0.06 | 1.05 | 1.05 | 0.13 |
| ML gate, trees | 0.18 | +1.3% | −26.2% | 0.11 | 1.13 | 1.13 | 0.13 |
| ML bet size, logistic | −0.57 | −6.1% | −67.5% | −0.07 | 8.42 | 1.91 | 0.03 |
| ML bet size, trees | −0.25 | −3.0% | −49.9% | −0.03 | 5.40 | 1.92 | 0.04 |
| *60/40, same days* | 0.63 | +6.0% | −30.1% | 0.25 | 0.92 | 0.92 | 0.54 |
| *SPY, same days* | 0.54 | +5.1% | −31.4% | 0.22 | 0.51 | 0.51 | 1.00 |
| **Bollinger reversion rule and ML on top (G49)**<br>2006-01 to 2025-09 | | | | | | | |
| the rule, no ML | 0.01 | −0.4% | −25.9% | 0.05 | 1.73 | 1.58 | 0.13 |
| ML gate, logistic | 0.29 | +2.5% | −26.7% | 0.15 | 1.91 | 1.75 | 0.12 |
| ML gate, trees | 0.25 | +2.1% | −26.5% | 0.14 | 1.96 | 1.77 | 0.12 |
| ML bet size, logistic | 0.17 | +1.3% | −21.4% | 0.14 | 7.09 | 2.61 | 0.03 |
| ML bet size, trees | 0.17 | +1.2% | −27.8% | 0.10 | 5.71 | 2.98 | 0.04 |
| *60/40, same days* | 0.63 | +6.0% | −30.1% | 0.25 | 0.92 | 0.92 | 0.54 |
| *SPY, same days* | 0.54 | +5.1% | −31.4% | 0.22 | 0.51 | 0.51 | 1.00 |
| **50/200-day trend rule, ML with more features (G52)**<br>2006-01 to 2025-09 | | | | | | | |
| the rule, no ML | 0.07 | +0.2% | −30.9% | 0.06 | 0.77 | 0.77 | −0.11 |
| ML gate, new features, logistic | 0.18 | +1.4% | −29.9% | 0.10 | 0.96 | 0.96 | 0.25 |
| ML gate, new features, trees | 0.25 | +2.1% | −25.4% | 0.14 | 1.05 | 1.04 | 0.23 |
| ML gate, old features, logistic | 0.22 | +1.7% | −25.9% | 0.13 | 0.97 | 0.97 | 0.26 |
| ML gate, old features, trees | 0.28 | +2.3% | −26.7% | 0.15 | 1.10 | 1.08 | 0.22 |
| *60/40, same days* | 0.63 | +6.0% | −30.1% | 0.25 | 0.92 | 0.92 | 0.54 |
| *SPY, same days* | 0.54 | +5.1% | −31.4% | 0.22 | 0.51 | 0.51 | 1.00 |
| **12-month trend rule, ML with more features (G52)**<br>2006-01 to 2025-09 | | | | | | | |
| the rule, no ML | 0.01 | −0.4% | −38.0% | 0.03 | 0.75 | 0.75 | −0.24 |
| ML gate, new features, logistic | 0.17 | +1.2% | −39.2% | 0.07 | 1.02 | 1.01 | 0.19 |
| ML gate, new features, trees | 0.17 | +1.3% | −32.6% | 0.09 | 1.08 | 1.05 | 0.13 |
| ML gate, old features, logistic | 0.17 | +1.2% | −37.9% | 0.07 | 1.02 | 1.00 | 0.19 |
| ML gate, old features, trees | 0.19 | +1.4% | −28.0% | 0.11 | 1.16 | 1.10 | 0.15 |
| *60/40, same days* | 0.63 | +6.0% | −30.1% | 0.25 | 0.92 | 0.92 | 0.54 |
| *SPY, same days* | 0.54 | +5.1% | −31.4% | 0.22 | 0.51 | 0.51 | 1.00 |
| **ML picks the direction, trained on return over cash (G55)**<br>2006-01 to 2021-12 | | | | | | | |
| 12-month trend rule, no ML | 0.04 | −0.1% | −35.7% | 0.03 | 0.69 | 0.69 | −0.26 |
| ML direction, logistic | −0.43 | −4.8% | −69.1% | −0.05 | 1.01 | 1.01 | 0.22 |
| ML direction, trees | −0.26 | −3.0% | −50.2% | −0.04 | 1.01 | 1.01 | 0.17 |
| ML direction + size, logistic | −0.17 | −2.2% | −53.6% | −0.02 | 5.35 | 2.77 | 0.04 |
| ML direction + size, trees | −0.20 | −2.5% | −44.7% | −0.03 | 3.05 | 2.11 | 0.08 |
| *60/40, same days* | 0.73 | +7.1% | −30.7% | 0.27 | 0.93 | 0.93 | 0.53 |
| *SPY, same days* | 0.57 | +5.3% | −31.0% | 0.21 | 0.51 | 0.51 | 1.00 |
| **ML picks the direction, trained on return over own drift (G55)**<br>2006-01 to 2021-12 | | | | | | | |
| 12-month trend rule, no ML | 0.04 | −0.1% | −35.7% | 0.03 | 0.69 | 0.69 | −0.26 |
| ML direction, logistic | −0.52 | −5.6% | −70.8% | −0.06 | 1.00 | 1.00 | 0.12 |
| ML direction, trees | −0.58 | −6.1% | −62.5% | −0.08 | 1.01 | 1.01 | 0.07 |
| ML direction + size, logistic | −0.76 | −7.9% | −77.9% | −0.09 | 10.92 | 5.39 | 0.01 |
| ML direction + size, trees | −0.42 | −4.6% | −53.2% | −0.07 | 3.18 | 2.25 | 0.06 |
| *60/40, same days* | 0.73 | +7.1% | −30.7% | 0.27 | 0.93 | 0.93 | 0.53 |
| *SPY, same days* | 0.57 | +5.3% | −31.0% | 0.21 | 0.51 | 0.51 | 1.00 |

<!-- END vol10 -->

## Recorded screens and gates

**Both tables: 10% max drawdown scale.** Not charted. These runs tested one signal or one gate each; their books were never meant as whole portfolios. Two passed their own test: duration carry on each Treasury ETF, and the trend gate on the equity risk-parity book. The other 27 failed theirs.

Those two passed on 2026-10-28 and 2026-10-24. Until 2026-12-13 this page read a dry run of them made on 2026-11-30, with data to 2025-09-30, because it had overwritten the recorded files. The recorded files are back (goal G4), and both rows now read them, to 2025-04. Duration carry stays at +1.0%. The trend gate goes from +1.3% to +1.1%, and its 60/40 from +2.0% to +1.9%. Both are still behind the 60/40, and nothing else on the page moved.

The dollar-trend row was corrected on 2026-12-27. The recorded run read the weekly dollar index before the Federal Reserve had released it. The row now reads the same rule with the release dates (`2026-12-24_what_gets_in/correct_051.py`): k 0.23 and +0.6% a year, before 0.32 and +1.2%. The run and its FAIL stay as recorded; no other row was read again.

<!-- BEGIN screens -->

| Recorded test | Spec hash | Made on | Days | k | Excess a year | 60/40, same days |
|---|---|---|---|---|---|---|
| Duration carry, each Treasury ETF on its own<br>`duration_carry_ts_idea049` | `ac9aa969` | 2026-10-28 | 2003-01 to 2025-04 | 0.57 | +1.0% | +2.0% |
| Breakout trend, 18 ETFs<br>`breakout_multi_track_a` | `8ac04a8d` | 2026-10-24 | 2005-01 to 2025-04 | 0.41 | +0.9% | +1.9% |
| Moving-average trend, 18 ETFs<br>`ewmac_multi_track_a` | `95a8b25d` | 2026-10-24 | 2005-01 to 2025-04 | 0.41 | +0.8% | +1.9% |
| Commodity carry, 5 futures<br>`commodity_carry_xs_idea053` | `b2237c67` | 2026-11-09 | 2010-07 to 2025-03 | 0.14 | +0.7% | +4.0% |
| Dollar trend<br>`dollar_trend_idea051` | `7c5b5f79` | 2026-11-09 | 2006-01 to 2025-03 | 0.23 | +0.6% | +2.0% |
| Treasury auction cycle<br>`auction_cycle_ts_idea074_rs3` | `8d054bd3` | 2026-12-08 | 2002-08 to 2025-09 | 0.51 | +0.5% | +2.1% |
| 12-month momentum, 18 ETFs<br>`tsmom_12_1_track_a` | `f2314dd5` | 2026-10-24 | 2005-01 to 2025-04 | 0.29 | +0.4% | +1.9% |
| Volatility spike<br>`vol_spike_idea052` | `c99db7a6` | 2026-11-09 | 2004-01 to 2025-03 | 0.15 | +0.2% | +1.9% |
| Bank-reserve drain<br>`reserve_drain_idea016` | `26053300` | 2026-11-06 | 2005-01 to 2025-03 | 0.25 | +0.2% | +1.9% |
| Credit-equity wedge<br>`credit_equity_wedge_idea017` | `6b4613fc` | 2026-11-09 | 2002-08 to 2025-03 | 0.33 | −0.1% | +2.0% |
| Oil shock<br>`oil_shock_idea054` | `667a0b74` | 2026-11-09 | 2006-06 to 2025-03 | 0.15 | −0.2% | +2.0% |
| Repricing of the Fed path<br>`policy_path_zq_idea050` | `5baf309c` | 2026-10-29 | 2010-06 to 2025-04 | 0.20 | −0.3% | +3.8% |
| Treasury issuance mix<br>`issuance_mix_xs_idea005` | `992ae1de` | 2026-11-04 | 2003-01 to 2025-03 | 0.51 | −0.4% | +2.0% |
| Stock-bond regime, hidden Markov model<br>`stock_bond_hmm_regime_idea001` | `db0b9ffb` | 2026-10-26 | 2003-01 to 2025-04 | 0.23 | −0.4% | +2.0% |
| Stock-bond correlation regime<br>`stock_bond_corr_regime_idea001` | `def9b106` | 2026-10-26 | 2003-01 to 2025-04 | 0.25 | −0.4% | +2.0% |
| Oil-beta diffusion<br>`oil_beta_diffusion_idea055` | `689f3581` | 2026-11-10 | 2006-04 to 2025-03 | 0.32 | −0.5% | +2.0% |
| 60/40 rebalancing flow<br>`rebalance_flow_6040_idea006` | `aabd0650` | 2026-11-03 | 2002-08 to 2025-03 | 0.57 | −0.5% | +2.1% |
| Betting against beta, equity ETFs<br>`bab_equity_xs_idea008` | `156a510d` | 2026-11-03 | 2002-08 to 2025-03 | 0.30 | −0.5% | +2.0% |
| Duration carry, Treasury ETFs against each other<br>`duration_carry_xs_idea049` | `7b57ae7e` | 2026-10-29 | 2003-01 to 2025-04 | 0.28 | −0.6% | +2.0% |
| Trend saturation, 18 ETFs<br>`trend_saturation_track_a_idea040` | `7287dfd4` | 2026-11-06 | 2005-01 to 2025-05 | 0.28 | −0.7% | +1.9% |
| Same-month seasonality<br>`seasonality_xs_idea056` | `9a7add10` | 2026-11-10 | 2002-08 to 2025-03 | 0.43 | −0.8% | +2.0% |
| Long-term reversal, country ETFs<br>`lt_reversal_country_idea062` | `f656fc18` | 2026-11-19 | 2002-08 to 2025-03 | 0.31 | −0.8% | +2.0% |

<!-- END screens -->

A gate switches a book on and off. "Without the gate" is the same book left on.

<!-- BEGIN gates -->

| Recorded test | Spec hash | Made on | Days | k | Excess a year | Without the gate | 60/40, same days |
|---|---|---|---|---|---|---|---|
| Trend gate on a 60/40's stock part (IDEA-086)<br>`cond_trend_gate_6040_equity_leg` | `b536673e` | 2026-12-12 | 2003-05 to 2025-09 | 0.86 | +2.8% | +2.2% | +2.1% |
| Stock-bond correlation gate on a 60/40's bond part<br>`cond_sbcorr_gate_6040_bond_leg` | `a03fd002` | 2026-10-27 | 2003-08 to 2025-04 | 0.31 | +2.0% | +2.1% | +2.0% |
| VIX term-structure gate on the equity risk-parity book<br>`cond_vix_term_gate_equity_rp` | `75f68e9a` | 2026-10-25 | 2008-01 to 2025-04 | 0.56 | +1.4% | +0.7% | +2.0% |
| Trend gate on the equity risk-parity book<br>`cond_trend_gate_equity_rp` | `1466c375` | 2026-10-24 | 2004-07 to 2025-04 | 0.99 | +1.1% | +1.0% | +1.9% |
| Realized-vol stress gate on the equity risk-parity book<br>`cond_rv_stress_gate_equity_rp` | `c761ce2f` | 2026-10-25 | 2008-03 to 2025-04 | 0.35 | +0.8% | +0.8% | +2.1% |
| Dispersion gate on the 18-ETF risk-parity book<br>`cond_thresh_disp_gate_track_a_rp` | `2e0d5034` | 2026-11-05 | 2012-03 to 2025-03 | 0.85 | +0.4% | +0.5% | +3.6% |
| Volatility-blend gate on the 18-ETF risk-parity book<br>`cond_vol_blend_track_a_rp` | `1615ca1a` | 2026-11-08 | 2013-02 to 2025-03 | 1.42 | +0.1% | +0.3% | +3.5% |

<!-- END gates -->

## What changed since the first version (02:29 this morning)

1. **The chart was on one scale and the table on the other.** Each scale now has its own chart with its own table under it.
2. **"No recorded strategy beats the 60/40" rested on 13 curves.** It now rests on 36 curves plus 29 recorded tests. The last one, IDEA-086, joined on 2026-12-13 and is the only one ahead of the 60/40.
3. **"G52 saved no daily returns" was wrong.** They were in the study folder, and G41's and G49's too. All three are now on the page.
4. **The Sharpe comparison for sector rotation used different dates** (0.74 against 0.66). On its own days it has 0.75 and the 60/40 has 0.77.
5. **Sector rotation now uses its newest run** (`dbc75d7c`, 2026-11-07) instead of the one the pool list points to (`0f63c0e1`, 2026-06-13). Both give +3.1%. The newer run stops in 2025-03, not 2025-09, so the 60/40 beside it now reads +3.6% instead of +3.8%. The first version also did not say that the strategy is retired.
6. **Weekly reversal was compared with baselines that start three years later.** On shared days it earns −0.7% against +2.0%.
7. **The base book's leverage was overstated.** Its total weight never passes 1.06, so k 1.44 peaks at 1.53 times capital, not 2.2, and fits an ordinary margin account.
8. **G55's models pick the direction;** they do not gate the trend rule.
9. **G55's returns are after costs.** The first version said this was not checked; the code that wrote them now confirms it.
10. **The base book is not the only book without stock exposure.** Several ML books have almost none either. The best of them earns +0.7% a year at a 10% max drawdown, against the base book's +1.8%.
11. The 60/40 now pays for its month-end trades.

## Method

- **Sizing.** A book with daily return $r$ and T-bill return $c$ becomes $c + k (r - c)$: hold $k$ of the book, keep the rest in T-bills. This changes the size of the bet, not its Sharpe.
- **10% max drawdown.** $k$ is searched until the worst fall from a peak is exactly 10%. Example: the 60/40 fell 32.6% in 2008–09, so you can hold only 0.30 of it.
- **10% volatility.** $k$ = 10% divided by the book's own volatility over T-bills. Example: the 60/40 moves 10.8% a year, so $k$ is 0.93.
- Both are after-the-fact comparisons, not sizing rules: $k$ is found with the whole history in hand.
- **Excess a year** is the compound yearly return of the sized book minus that of T-bills over the same days.
- **Sharpe** is the average return over T-bills divided by its volatility, on a yearly basis. It is the same at every $k$.
- **The range around the Sharpe gap** comes from drawing whole months at random 4,000 times. Wide means the history is too short to rank the two.
- **T-bills:** FRED DTB3, each day's rate used only once it was published.
- **Which run:** the newest recorded run of each strategy. The screens' books are dated open to open, so their days are shifted a few hours against the 60/40's closes.
- Every charted daily return is in `data/streams.csv.gz` and every number in `data/two_scales.json`. `two_scales.py` rebuilds the page; it needs the main checkout's `data/` folder and G55's files, which are not in git. A second, separate calculation from the saved returns gives the same numbers.
