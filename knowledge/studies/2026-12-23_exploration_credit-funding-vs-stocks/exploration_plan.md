<!-- 2026-12-23: G279 plan, written by the explore-credit session, committed before any value below is loaded.
Before this commit only the date coverage of each series (first day, last day, count) was read. A panel added later is
listed at the end with its date. -->
# Plan: credit spreads and funding, are they the same thing as stocks (G279, IDEA-016 and IDEA-017)

*2026-12-23 · committed before any value is loaded · page: `2026-12-23_信用利差和资金面_数据探索.html` in this folder*

**What this page is.** One exploration for two cards that were both screened in November 2026 and did not pass: IDEA-016
(reserves over bank assets) and IDEA-017 (tight credit spread against normal stock valuation). Both read credit or funding to
decide how much stock to hold. The page asks what those readings are made of. Nothing is tested: the two recorded results are
quoted from the cards and the signal ledger.

## Questions

1. **Who turns first?** Around the NBER peaks of 2001, 2007 and 2020, and around every SPY fall of 20% or more: the day of the stock high, of the spread low, of the spread alarm, of the first lending-survey alarm.
2. **How often is there an alarm without a fall, and a fall without an alarm?**
3. **How much of the spread's movement is the stock market in the same month?** By period, and without 2008 and 2020.
4. **What does high yield earn after stocks and Treasuries of the same day are taken out?** With and without 2008 and 2020, and with the lagged stock days that stale bond prices need.
5. **What did the two signals look like?** When on, how often, made of what.

## Series (all in the lake; one vendor each)

| Series | What | From | Used as |
|---|---|---|---|
| SPY, IEF, HYG, LQD, BKLN, SHYG, GLD, GSG (yfinance, total return) | stocks, 7-10y Treasuries, high yield, investment grade, bank loans, short high yield, gold, commodities | own first day | daily and monthly |
| BAA10Y (FRED, Moody's) | Baa yield minus 10-year Treasury | 1993-01 (RES-001) | daily; spread only |
| BAA, AAA (FRED, Moody's) | their difference only | 1993-01 | monthly; spread only |
| DRTSCILM | net share of banks tightening business loans | 1993-01 | quarterly |
| WRESBAL, TLAACBW027SBOG | reserves, bank assets | 2002-12 | weekly |
| WALCL, WTREGEN, RRPONTSYD | Fed assets, Treasury's account, reverse repo | 2002-12 | weekly, one description of what moves reserves |
| DFF, DTB3 | overnight rate minus 3-month bill | 1993-01 | daily |
| DGS10, DFII10, CPIAUCSL, DTWEXBGS, INDPRO | 10-year yield, real yield, CPI, dollar, output | 1993-01 or later | monthly |
| saved features of the two recorded runs (`data/signal_runs/.../02_features`, `03_scores`) | the signals as they were | own | read and redrawn, never evaluated |

**Not available, named and not replaced:** the Chicago Fed financial conditions index (NFCI) is not in the lake; an old,
unregistered file has 104 weeks from 2024-03, no recession in it, not used. The same for SOFR. TED spread, St. Louis stress
index: none. JNK is not in the lake; HYG carries the high-yield part. ICE spread values are not opened.

## Rules fixed now

- **Cut-off** 2025-09-30, applied when loading. Stocks, BAA10Y and Treasury yields from 1993-01-01 (RES-001).
- **A fall:** SPY total return 20% or more below its highest earlier close; from the day of the high to the day of the low, ended when the high is regained. Falls between 15% and 20% are listed as near misses, not counted.
- **Spread alarm:** BAA10Y stands 0.80 percentage points or more above its lowest value of the past 252 sessions (the 0.80 of the earlier high-yield page, there monthly). First such day = alarm. A gap of more than 252 sessions without the condition starts a new episode. Episode = from that low to the highest spread inside it.
- **Lending alarm:** net tightening of 20% or more, first quarter of a run; runs separated by fewer than 4 quarters are one episode. Dated by the survey quarter and, separately, by the day it was public (55 days later).
- **Funding alarm:** the 20-session mean of (overnight rate minus 3-month bill) at 0.50 points or more; same 252-session gap rule. Reserve signal of IDEA-016: one-year change below zero.
- **Alarm with or without a fall, decided by hindsight dates only.** An alarm belongs to a fall when the episode (low to highest value) overlaps the days from the stock high to the stock low. Reported: the order of the dates and how far SPY already stood below its high ON the alarm day (known that day). **Not computed: any return after the alarm day, how much of the fall was left, or any average by alarm state.**
- **Sensitivity of the count:** thresholds 0.60 and 1.00 (spread), 10 and 30 (lending), 0.30 and 0.70 (funding), all shown.
- **Correlations across time run one way only:** stock return of month t-k (k = 0 to 6) with the spread change of month t. The other way round (spread today, stocks later) is a counted look and is not run.
- **Same-month share:** R-squared of the monthly spread change on SPY's return of the same month, then adding the 10-year yield change (part of the spread by construction, so shown apart). Periods 1993-2002, 2003-2012, 2013-2021, 2022-2025; without 2008-09 to 2009-06 and 2020-02 to 2020-06. Month-end reading against readings 5, 10 and 15 sessions earlier.
- **High yield after stocks and Treasuries:** excess daily return on SPY and IEF excess returns of the same day; again with SPY's two previous days; monthly. Intercept a year with t-value and the number of months; by period; without the two crises; the largest years by name. Betas are full-sample: the leftover is a description, not something one could have held.
- **Scale:** two return series are compared at the same 10% volatility a year above cash, scaled with the whole window, display only; beside Sharpe always the largest drawdown and the mean in SPY's worst tenth of months.
- **Policy cycles** (dates as in the Treasury exploration of 2026-12-22): hikes 1994-02 to 1995-02, 1999-06 to 2000-05, 2004-06 to 2006-06, 2015-12 to 2018-12, 2022-03 to 2023-07; cuts 1995-07 to 1996-01, 1998-09 to 1998-11, 2001-01 to 2003-06, 2007-09 to 2008-12, 2019-07 to 2020-03, 2024-09 on. Levels and changes inside each, no return after a turn.
- **Few cases:** three recessions and a handful of falls. Each is listed with its own dates; no average without the cases beside it.

## What would surprise me

- The spread low coming before the stock high by several months in most falls (credit first). I expect the two within weeks of each other, and stocks first in 2020 and 2022.
- A 20% fall with no spread alarm. I expect 2022 to be one, since that fall came from rates.
- Same-month stocks explaining less than a third of the spread's movement. I expect about 40 to 50% in crises and much less in calm years.
- High yield keeping a clearly positive intercept after stocks and Treasuries. I expect near zero.
- Reserves over bank assets falling before stock falls. I expect it to rise after them, because the Fed adds reserves once markets break.

## What I will not look at

- Any later return sorted by a spread, a survey, a funding rate or either signal; the two screens' forward-return files.
- Data after 2025-09-30, the reserved years, ICE and exchange data, VIX day by day.
- A new version of either signal, a threshold chosen by result, or a new test.
- What the credit pages of IDEA-100, 110 and 111 already show (tails of high-yield funds, spread lows before eleven recessions, the spread's cycle and credit position): linked, not repeated.

## Changes made after the first run (2026-12-23)

Written after the results of the first run were seen. No threshold, period or cut-off above was changed.

- **Spread low before a stock high:** searched in the 12 months before the high, the alarm rule's own window. The first run used 24 months and gave a date at the edge of the window for 2020 (2018-02-21).
- **Recession table:** the alarm still standing at the peak, or the first one after it, is taken. The spread low is left out there; the earlier high-yield page has it for eleven recessions.
- **Added:** alarm day against SPY's one-year high (known that day); share of days over the line in the 1997 to 2001 funding run; the 10-year yield change on the largest spread days; the equal-volatility table by period; daily, weekly and quarterly shares; quarterly survey against earlier stock quarters.
- **Added, then removed the same day:** the deepest point of SPY inside each spread alarm's span. Part of that span lies after the alarm, so it told how much further stocks fell, which this plan rules out. It was computed and seen for the seven alarms, then taken out of the script, the saved results and the page. In its place: whether the alarm's dates overlap one of the near misses of 15% to 20% listed by the rule above, and the 2011 fall (18.6%) named as a stock fact because it began below the 2007 high.

## Changes made by the second reader (2026-12-23)

Written after a second agent recomputed the page from the raw files and read it. No threshold, period or cut-off was changed, no look was added.

- **Added:** the spread change on stocks of this month and last month, then the 10-year yield (R-squared); the same with the spread taken over the 30-year Treasury, because Moody's bonds have 20 years or more to run (DGS30, months 2002-02 to 2006-02 left out: not an official yield, FRED-KI-3); the quarterly share without the crisis quarters; the four credit funds on the months all of them have (2013-11 on); what high yield leaves without 2009; SPY's correlation with the spread on each asset's own window.
- **Corrected:** "commodities move with the spread as strongly as stocks" compared a 2006 start with a 1993 start; on the same months stocks are stronger. Chart 2's title said most alarms fall inside the big falls; 6 of 15 do.
- **Taken off the page:** the column of daily intercepts for the four funds (still in `results.json`).
