<!-- 2026-12-23: G279 plan, written by the exploration agent "explore-treasuries" for the research lead, committed before
any series below is loaded. A panel added later is listed in the last section with its date. -->
# Plan: US Treasuries, how long to hold (cards IDEA-005, IDEA-049, IDEA-050; G279)

*2026-12-23 · committed before any data is loaded · page: `2026-12-23_美债拿多长_数据探索.html` in this folder*

**What this page is.** One exploration for three cards that all answer "how long a Treasury to hold": 005 (which part of
the curve has too much supply), 049 (what the curve pays while it stands still), 050 (where the Fed is expected to go).
The market page `2026-12-22_exploration_treasuries` already shows the products, the yields since 1993, the principal
components, the daily tails, the drawdown lines, inversions and recessions, the policy cycles, auctions and holders.
None of its charts is drawn again; the page links to it.

**Known before the plan.** The author has read the three cards, their recorded screens, their review and the text of the
market page (IEF -23.9% and TLT -48.3% from 2020-08 to 2023-10; SPY-TLT +0.65 in 2021-23). So nothing about those two
facts can count as a surprise here.

## Questions
1. How much of what duration earned came from the coupon above cash, how much from rolling down, how much from yields
   falling, by maturity and by period?
2. At the same 10% volatility, which maturity was paid best, fell furthest, and helped in the worst stock months?
3. How are weekly and monthly returns distributed by maturity at the same volatility?
4. What moved in the same month: recession, inflation level and direction, Fed hiking and cutting, credit spread?
   Did the 2-year yield move before the Fed, and by how many months?
5. Does the yearly stock-bond correlation line up with the year's inflation, and which years make it?
6. What did each card's signal look like: made of what, on how often, how many turns? How often did they agree?
7. The falls of 1994, 2013 and 2022: how far did yields rise, how much did each maturity lose, how much did the
   coupon give back, and what did the signals read in those same months?

## Series and windows (all cut at 2025-09-30 when loaded)
- FRED, from 1993-01-01 (Treasury yields of 1970-1992 are reserved): DGS2, DGS5, DGS10, DGS30, BAA10Y, DTB3, DFF, DFII10
  (from 2003); CPIAUCSL from 1992-01 (only to form the 12-month change of 1993); DTWEXBGS from 2006.
- ETF bars (total return): SHY, IEF, TLT from 2002-07, TIP from 2003-12, SPY from 1993, GSG, GLD.
- Saved files of the recorded screens, read only, never run again: scores, carry and roll-down of 049 (to 2025-04-28);
  scores and features of 005 (to 2025-03-25). Card 050's signal is made of exchange prices and is **not** shown. Its public
  stand-in, written on the card itself, is described instead: 2-year yield minus the Fed funds rate, called a stand-in
  everywhere.
- NBER dates: `knowledge/shared/eda/nber_cycles.yaml`. Fed cycle dates: the ones checked in the market study.

## Rules fixed now
- **Computed bond returns** (years before the funds, and one yardstick for all three falls): each month end buy a par bond
  of 2, 5, 10 or 30 years at that day's yield, one month later reprice it on that day's curve. Exact arithmetic on FRED
  yields, always labelled 按收益率算出来的. Three parts that add up: coupon minus the bill rate; roll-down (the curve stands
  still for the month); the yield change (the rest). Checked against SHY, IEF and TLT on the months both have. The 30-year
  yield steps on 2002-02-19 and 2006-02-09 (it was not published between them): those two months are left out for 30 years.
- **Periods:** 1993-2001, 2002-2009, 2010-2019, 2020 to 2025-09.
- **Same volatility:** excess return over the bill, times one number for the whole window so that it runs at 10% a year.
  Display only. Beside it: largest fall, and the mean in the worst tenth of SPY months.
- **Falls:** from the month-end low of the 10-year yield to the month-end high after it, inside 1993-10 to 1994-12,
  2012-12 to 2013-12, and 2021-12 to 2022-12.
- **States** are states of the same month: recession = NBER; inflation = that month's 12-month CPI change, below 2%, 2 to 3%,
  above 3%; direction = that change against the one three months earlier; Fed = inside a hiking cycle, inside a cutting
  cycle, neither, by the cycle dates (known only afterwards).
- **Direction of a signal for the agreement table:** 049 says long when its IEF score is above zero; the stand-in of 050
  when the 2-year is below Fed funds; 005 when TLT's score is above SHY's; trend when the IEF return from 12 months to 1
  month ago is above zero (the baseline the three screens already used). Month ends, beside all other days.
- **Lead and lag** only between yields and the Fed funds rate, and only the side where the yield moves first (0 to 12
  months). The other side would show bond moves after a known policy move.

## What would surprise me
- That the roll-down is as large as the coupon part for any maturity.
- That 2-year notes were not paid best at the same volatility.
- That the three cards' signals agree in more than two thirds of months.
- That yearly inflation does not separate the years of positive and negative stock-bond correlation at all.
- That monthly returns of long bonds are skewed to the left (they carry positive convexity).

## What I will not look at
- Any bond, fund or stock return after a signal, a yield level, a curve slope or a state. That includes "starting yield
  against the next ten years", the average Fed funds rate after a given 2-year yield, and returns of the months after an
  agreement of the signals.
- The recorded screens' forward-return files; no screen, condition or spec is run or scored again.
- Any CME number, the 050 signal included. No Treasury yield before 1993. Nothing after 2025-09-30.
- No resampling, no made-up data. No growth curve of any rule.

## Page
先看结论 · 这是什么东西 (worked example) · 三张卡 (one section each) · 信号合不合 · 分布 · 和宏观的关系 · 不同时期 · 三次大跌 · 和别的东西的关系 ·
数据 · 能衍生的想法 (at most three) · 还不知道的. Six to twelve charts.

## Changes after the first run
2026-12-23, after the results were seen. All of it is description; no panel was dropped.
- Added: the arithmetic of one year on an unchanged curve on five fixed dates, with the rate rise that would eat it (the
  worked example needed it).
- Added: the computed bonds measured over the funds' own window (2004-01 to 2025-09). The computed 2-year note was best
  at the same volatility and the fund SHY was not; most of that gap is the years, not the instrument.
- Added: the same-month difference between the 2-year and the other maturities at the same volatility, with its t-value.
- Added: a count of years with inflation below and above 2%, because the three planned groups hid where the sign
  separates. The 2% line was chosen after the picture was seen, so it is a description and no rule.
- Added: how long each spell of a signal lasted, and example values of the private-supply number of IDEA-005.
- 050 is shown only through its stand-in (Fed funds less the 2-year yield): the card's own signal is computed from
  exchange prices.
- The computed series start in 1993-02 because Treasury yields before 1993 are reserved.

2026-12-23, by the second reader, after recomputing the page's numbers with separate code.
- Taken out: how many month ends inside the falls of 2013 and 2022 each card's reading said long (question 7, second
  half). It set readings beside a known fall, which is close to a look at the return that followed.
- Taken out: the recorded test numbers of IDEA-050, because they were computed from exchange prices; words instead.
- Added: each hiking and cutting cycle on its own, and the four maturities without the easings of 2001-03 and 2007-08
  (chosen after seeing that they carry the average); the 5-year against the 30-year; a table of the real funds with
  drawdown and the worst stock months; medians beside means.
- The cards' readings now come after the panels about the bonds themselves.
