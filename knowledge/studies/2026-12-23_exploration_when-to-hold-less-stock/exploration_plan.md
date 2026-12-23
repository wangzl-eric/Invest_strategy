<!-- 2026-12-23: G279 plan, written by exploration agent "explore-shares" for the research lead, committed before any price,
yield or index value was loaded. A panel added later is listed in the last section with its reason. -->
# Plan: US stocks, when to hold less (美股：什么时候少拿一点)

*2026-12-23 · one market exploration that serves IDEA-001, 008, 036, 037, 040, 047, 048 and 052 · page:
`2026-12-23_美股什么时候少拿一点_数据探索.html` in this folder*

**What this page is.** Eight cards ask the same thing with different gauges: when should a book hold less stock (or, for
IDEA-052, more). All eight were screened between 2026-10-24 and 2026-11-08. The page describes what the gauges look at,
when each was on, how far they agree and where each stood in the falls of the S&P 500; then US stocks themselves. It
decides nothing and tests nothing.

## Questions

1. When was each gauge on, how often, in how many separate spells, and in which years?
2. Do they say the same thing? For each pair, on days both can be read: how often one is on while the other is on,
   against how often the other is on at all.
3. In each fall of 10% or more: how many sessions after the high did each gauge first come on, how much had the index
   already lost that day, and how many sessions after the low did it go off?
4. How much stock did each rule hold on average? Is "less stock" a better description than "stock at better times"?
5. Is a reading on the last day of the month a fair picture of the month? (Every recorded rule trades monthly.)
6. How are days and months of US stocks distributed; does volatility cluster; how deep, how long, how long the way back?
7. What do recessions, CPI, Fed moves, yields, real yields and the credit spread have to do with it, in the same month,
   and in what order did they turn?
8. What moved with US stocks and what against them, on average and in the worst tenth of stock months?

## Series

| What | Series (one vendor each) | Read |
|---|---|---|
| US stocks and others | yfinance ETF bars, total return: SPY, IWM, EFA, EEM, IEF, TLT, GLD, GSG | daily, from 1993-01-29 or the fund's start |
| cash | FRED DTB3 (yield, turned into a daily accrual) | from 1993-01 |
| VIX and its three-month sister | FRED VIXCLS, VXVCLS (from 2007-12) | used inside the switches; shown by month or as counts only, never day by day |
| macro | FRED CPIAUCSL (from 1992-01, for the 1993 change), DGS10, DFII10 (from 2003), BAA10Y, DTWEXBGS (from 2006), DFF (to check typed policy dates) | from 1993-01 |
| recessions | NBER dates, `knowledge/shared/eda/nber_cycles.yaml` | |
| recorded runs | `data/signal_runs/<id>/<hash>/`: saved signal, weights and book returns of the recorded screens and conditions | as saved, to 2025-03 / 2025-05 |

Everything is cut at 2025-09-30 when loaded. No stock price or Treasury yield before 1993 is read (RES-001, RES-002).

## The gauges, fixed now

Plain versions on the S&P 500 fund, computed at the close, so that all of them are comparable and run to 2025-09-30. They
are descriptions, not the cards' specs; where a recorded run saved its own gauge, the agreement with it is printed.

| Name on the page | On when | Card | The card then holds |
|---|---|---|---|
| 趋势向下 | 252-session total return below the return of bills over the same sessions | 037 | less |
| 波动很高 | 21-session volatility above the 97.5th percentile of its own past (expanding, first read after 756 sessions) | 047 (its comparison rule) | less |
| 波动高于长期平均 | 63-session volatility above its own mean over the past 2,520 sessions (at least 756) | 048 | less (a dial: share = target / volatility) |
| 恐慌曲线倒挂 | VIX / VIX3M above 1.10 | 047 | less |
| 恐慌突然升高 | log(VIX / its 252-session median) above 0.2 | 052 | MORE |
| 已经跌了一成 | total-return index 10% or more below its 252-session high | none; the yardstick | |
| 股债一起动 | 126-session correlation of SPY and TLT above 0 | 001 | less in BONDS, not in stock |
| 涨到一年高位 | place inside the 252-session range at 0.9 or above | 040 | less |
| 触发点挤在一起 | the saved percentile of IDEA-036's run below 0.20 | 036 | half |

IDEA-008 is no switch: it says which funds to hold. For it the saved betas are described (who was low-beta, how stable).

**Dials for IDEA-048.** Stock share = min(1, 15% / volatility), once with the 63-session volatility and once with the
card's blend (70% exponential average with span 35, 30% ten-year mean). Shown: the average share, by year and in falls.

**Falls.** The rule of `2026-12-22_exploration_selloff-end`: from a 252-session high of the total-return index, counted
once 10% below, low = lowest close, over at the next 252-session high. The way back is measured to the old high itself.

**Phases.** Falling = from the high to the low; climbing back = from the low to the old high; the rest = neither. The low
is known only afterwards, so a share by phase describes history and is not a signal. It is the closest this page comes to
the forbidden read; no return of any phase is averaged beside a gauge.

**Fed.** Hiking 1994-02-04 to 1995-02-01, 1999-06-30 to 2000-05-16, 2004-06-30 to 2006-06-29, 2015-12-16 to 2018-12-19,
2022-03-16 to 2023-07-26; cutting 1995-07-06 to 1996-01-31, 1998-09-29 to 1998-11-17, 2001-01-03 to 2003-06-25,
2007-09-18 to 2008-12-16, 2019-07-31 to 2020-03-15, 2024-09-18 to the end of the data; otherwise on hold (as in
`2026-12-22_exploration_treasuries`). CPI level: change over twelve months below 2%, 2 to 3%, 3% and more, same month.

**Recorded books again.** The saved returns of the recorded condition tests, with and without the gauge, scaled to 10%
volatility a year over the whole window (display only), above cash: Sharpe ratio, largest drawdown, mean in the worst
tenth of S&P 500 months. These re-state a finished test; the recorded verdict stays the verdict.

## What would surprise me

- A gauge that came on before the high in more than a few of the falls.
- The gauges disagreeing half the time or more although all are said to measure "stress".
- The trend rule and "volatility high" holding the same average amount of stock.
- Month-end readings missing most of the alarms of the VIX curve (the card suggests it: 5 of 209 month-ends).
- Bonds not having risen in the worst tenth of stock months in the 2020s.
- Months that look normal: I expect fat tails in days and much thinner ones in months.
- Most falls of 10% having no recession behind them.

## What I will not look at

- Any return after a gauge switched on or off, over any horizon, or any average return by yesterday's gauge. That is a
  counted look. If it happens by accident the report says so.
- The saved forward returns of the recorded runs (`04_eval/fwd_excess_primary`, `ic_daily_primary`, `adj_open`).
- Any new threshold, any variant of a recorded spec, any "better" combination of gauges.
- VIX or its cousins drawn or printed day by day; Cboe, CME or Databento files. VIX comes from FRED only.
- Data after 2025-09-30; stocks and yields before 1993; simulated or resampled numbers.
- For Baa yields: the spread only, with its source line.

## Panels planned (six to twelve charts)

gauges by year on a strip · agreement table · first alarm in each fall · share on by phase · average stock held · days and
months against a normal curve · volatility clustering · falls by depth and length · recessions against highs and lows ·
same-month return by CPI and Fed phase · decades at equal volatility · correlation with other assets, on average and in the
worst tenth of months.

## Changes made after the first run

- Added `limits`: what the 97.5% limit of the realised-volatility gauge was at three dates and how high volatility went in
  each fall. Reason: the gauge never came on in 2022 and the page has to say why.
- Added the largest drawdown with interest counted, beside the one above cash. Reason: the recorded trend test had the
  gated book with the smaller drawdown (10.5% against 11.9%, at 4.6% volatility, interest counted); at 10% volatility above
  cash the order turns.
- Added the average cash and short-bond weight of the recorded books: two of them hold only 7% stock, so they say little about
  how much US stock to hold.
- Worked examples: SPY in 2008, 2022 and 2024; five gauges worked through on one day, 2020-02-28. Earlier versions showed
  several month ends of 2020 (the first also each month's return). Both were taken out, because the rows after a switched-on
  month end read as what came after the signal.
- Not computed on purpose: how often an alarm was followed by no fall. That is a look at what comes after a signal.
- Second check (2026-12-23, another session): added the stock held at 10% volatility, on all days and in the worst tenth of
  stock months, and the book without the trend gauge cut to the same sensitivity to the S&P 500. Reason: the page said the
  gauge helps because it always holds less stock; at equal volatility it does not hold less on average. These re-state the
  recorded weights and returns; the months are sorted by the market, not by a gauge.
- Second check: added "2020s without 2022" for the other assets. Reason: the fall of Treasuries in bad stock months since
  2020 comes from 2022 alone.
- Charts drawn: twelve. The falls against the gauges are numbered 3 and 4 on the page.
