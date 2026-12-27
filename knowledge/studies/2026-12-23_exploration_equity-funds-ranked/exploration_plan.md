<!-- 2026-12-23: G279 plan, written by the agent explore-equityfunds for the research lead, committed before any data of
this study is loaded. A panel added later is listed in the last section with its date. -->
# Plan: the pool of US-listed equity ETFs that six cards rank or time (数据探索, G279)

*2026-12-23 · committed before any data is loaded · page: `2026-12-23_股票基金互比_数据探索.html` in this folder*

**Cards served:** IDEA-006, IDEA-051, IDEA-054, IDEA-055, IDEA-056, IDEA-062. All six were screened and failed. Their
recorded results are quoted, nothing is tested again.

**What the cards really are** (read from the cards and the specs, before any data):

| Card | Signal | Funds | Does it rank funds? |
|---|---|---|---|
| 006 | month-to-date drift of a 60/40 SPY/IEF book, scored only in the last 5 weekdays | SPY, TLT | no: two legs with opposite sign |
| 051 | minus the 63-session log change of the broad dollar | EFA, VGK, EWJ, EEM, INDA, EMB | no: one score for all six |
| 054 | minus the 21-session log change of USO | SPY, EFA, VGK, EWJ, INDA, EEM | no: one score for all six |
| 055 | each fund's oil beta beyond SPY (252 sessions) times USO's 21-session change | 12 core equity ETFs | yes |
| 056 | same-calendar-window return of earlier years minus the fund's own average | 12 core equity ETFs | yes |
| 062 | minus the return from 60 to 12 months ago | 22 country ETFs | yes |

None of the six is a momentum, low-volatility or quality rank. The task text names such ranks as examples; the page says
what the cards hold. Three of the six give every fund the same score, so "how do six rankings agree" can be asked only of
three; for the others the question is how often two cards lean the same way on the same fund.

## Pool

31 equity ETFs = the union of the cards' equity funds: SPY IWM QUAL USMV IWD IWN IWO (US), EFA EEM (baskets), VGK EWU
EWG EWQ EWL EWI EWP (Europe), EWJ, EWA EWC (rich resource exporters), EWH EWS (Hong Kong, Singapore), FXI EWT EWY INDA
VNM EIDO (emerging Asia), EWZ EWW EZA KSA (other emerging). TLT, IEF, EMB only for the two cards that use them.
Groups are equal-weighted averages of the funds that trade in that month; EFA and EEM stay out of the group averages
because they hold the same countries again. VGK is out of the Europe average for the same reason.

- **Long balanced set:** the 12 country funds of March 1996 plus SPY, 1996-04 to 2025-09.
- **Main window for groups:** 2001-01 to 2025-09.
- **Everything is cut at 2025-09-30 when it is loaded.** Saved scores and books of the recorded runs end 2025-03-25.

## Questions and panels

| § | Question | Series and rule fixed now |
|---|---|---|
| 1 | How alike are the funds? | monthly returns; pairwise correlation; share of the first principal component; R² on the equal-weighted pool; by period (2001-09, 2010-19, 2020-25) and rolling 36 months on the long balanced set |
| 2 | How far apart are best and worst in the same month, and when is it wide? | cross-sectional standard deviation, and best third minus worst third **of the same month** (a fact about that month, sorted by that month's own return); by NBER recession, by the pool's own month (worst tenth, rest), by the VIX third of the month (group averages only) |
| 3 | Shape and tails | relative monthly return of a fund (fund minus pool average) and the pool itself against a normal of the same width; skew, excess kurtosis, worst and best months with dates and fund |
| 4 | Which groups move with the economy? | same-month correlation of each group's return relative to the pool with: the change of the Philadelphia Fed manufacturing index (the lake has no ISM), the change of 12-month CPI inflation, the change of the 10-year nominal and real yield, the dollar's return, USO's return, the change of the Baa minus Aaa spread. With months and t (Newey-West 3) |
| 5 | Who turned first around recessions? | month of the high and low of each group's total return index around the peaks and troughs of 2001, 2007-09 and 2020, in months from the NBER month; every value listed |
| 6 | Different times | per group: excess return over cash at equal 10% volatility by the three periods, Sharpe, largest drawdown, mean in the pool's worst tenth of months; year by group table of relative returns |
| 7 | Other assets | correlation of the pool and of groups with Treasuries (IEF), gold (GLD), oil (USO), the dollar: all months, and SPY's worst tenth of months |
| 8 | What did the six signals look like? | **from the saved `scores.parquet` of the recorded runs, never evaluated again**: when on, how large, made of what; share of months each fund is in the top third; how much of the score's variance is the fund's own average (a standing position); how many of the top third are the same one month later; month-end read against the read on the 10th session of the month |
| 9 | Do the cards agree? | month-end saved scores: for every pair of cards and every fund both score, the share of fund-months with the same sign (ranking cards: above or below the median of the date), with the count |
| 10 | What did the recorded tests say? | table and one chart from `report.md`, `signal_eval.json` and the saved daily book returns: mean rank correlation with its t, and the saved signal book beside the saved equal-weighted book, both at 10% volatility, with the largest drawdown and the worst tenth of the pool's months |

## What would surprise me

- the first component below half of the variance outside 2008 and 2020 (I expect 65 to 80%);
- the spread between best and worst being wider in calm months than in recessions;
- US small companies being closer to emerging markets than to large US companies;
- a five-year loser list that changes quickly (I expect the same handful of countries for years);
- the oil ranking and the calendar ranking agreeing more than half the time by a wide margin.

## What I will not look at

- No return after a ranking or signal date, sorted by that signal, beyond what the recorded runs saved. That covers
  momentum, reversal and low-volatility sorts of this pool too: their later return is not computed.
- No macro number of a month against a fund return of a later month. The other direction (fund return first, macro later)
  is not computed either, except the dated highs and lows in §5.
- For card 006: the drift is described, not what SPY or TLT did in the days after.
- Nothing after 2025-09-30. No reserved window: no Treasury yield or US stock return before 1993, no exchange-rate series
  DEXJPUS or DEXUSEU, no pysystemtrade file.
- No exchange data. VIX only as an average by group of months, never drawn.
- No bootstrap, no simulation. No growth curve: no fund group has a model id, so tables and bars are used.

## Reading rules

Equal-volatility scaling uses the whole window and is for display only. Mean, median and count are given together, and the
months or funds that make the difference are named. Every relation is shown with and without 2008-09 to 2009-03 and
2020-02 to 2020-04. Cash is the 3-month bill rate (DTB3).

## Changes made after the first run

All on 2026-12-23, after the first run was read:

1. §5: the search for a group's high now ends at the recession's last month (2020 lasts two months, so the old window ran
   into the new highs of August 2020).
2. §10: the bill rate is charged only on days a saved book holds funds (card 006 holds nothing on 77% of the days), and
   with the sign of the position for cards 051 and 054, whose books are wholly bought or wholly sold. The first run
   charged it every day and to the bought side only.
3. §2: the states are also read on the same 13 funds, because the number of funds grows from 13 to 22.
4. §8: added, still about the signals only: the average rank by calendar month for card 056, and the oil beta behind card
   055 (its saved score divided by the saved oil move).
5. §8: the month-to-month rank correlation of card 055 is also split by whether the oil move kept its sign (saved score
   against saved score, no return).
6. §10: the saved books' returns by calendar year, and without 2008-07 to 2009-06, to see which years make card 051's
   book look good. The page's first text credited 2008; the numbers say 2020 and 2022, and the text was corrected.

Changes made by the second reader, the same day, after recomputing the page from the raw files:

7. §2, §8: the top and the bottom third now hold the same number of funds, round(n / 3), as the spread of §2 already did.
   A rank share above 2/3 held 8 of 22 funds at the top and 7 at the bottom, so the average fund was "at the top" in 35.6%
   and "at the bottom" in 31.9% of its months. Brazil 42% / 41% became 40% / 41%, Vietnam's share in card 062's top
   third 82% became 79%.
8. §2: added, the same count after each fund's gap to the pool is divided by its own standard deviation (whole window, for
   display), and the rank correlation of that standard deviation with the time spent at both ends (0.96).
9. §4: added, the dollar row after the pool's own move is taken out of both sides. US funds move less than the pool and
   the pool falls when the dollar rises, so part of +0.67 is only that; +0.43 is left (Japan: +0.47 becomes +0.07).
10. §1: the worked example quoted the mean of the 22 country funds (+11.5%) as the pool; the pool of 31 rose 10.4%.
11. §6, §10: the drawdowns are from month ends, and the page now says so and gives one daily figure beside it.

Correction, 2026-12-27 (G302), after the page was public:

12. §8 to §10: the run of card 051 read the weekly dollar index before the Federal Reserve had released it. Its scores and its
    signal book now use the release dates (`2026-12-24_what_gets_in/correct_051.py`). At 10% volatility the book's Sharpe
    ratio goes from 0.28 to 0.17 (equal weight 0.22), its deepest month-end fall from 16% to 27%, its average in the worst
    months from +3.0% to +2.3%; 2020 stays its best year and 2010 becomes its worst (-23%). With the old files the code gives
    the old `results.json` back byte for byte. The recorded correlation, t and p stay as recorded: nothing was tested again.
