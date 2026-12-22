# G248 exploration plan: when is a sell-off over

Written by the research lead on 2026-12-22, before anyone had looked at a sign; the owner's direction is DX181. Copied
here by the researcher (bond-state, Claude) without changes to the rules.

**Question.** On the day itself, what says that the forced sellers are done, and how often was each sign wrong?

**Idea.** A fall ends when those who must sell have sold, not when the news gets better. Three things can show it:
selling dries up (volume, realized volatility, sectors at new lows), somebody with a balance sheet buys (central bank,
insiders), protection gets cheaper while prices are still low (VIX, VIX against VIX3M, the credit spread).

## Fixed before looking

1. Falls: SPY total return index, 1993-01-29 to 2025-09-30. A fall starts at the 252-session high, counts once the close
   is 10% or more below it, and is over at the next 252-session high.
2. False ends: a low from which the index rises 10% or more and then falls below that low again.
3. Credit: BAA10Y up 100 bp or more from its lowest value in the last 12 months or since the last widening ended,
   whichever is later; over once half of the widening is given back.
4. One rule for every "past its peak" sign: the measure has given back one third of its rise (highest value so far in the
   fall minus its value on the day of the price high). A new peak withdraws the sign; it may fire again; every firing is
   listed. One fifth and one half stand beside it in one table only.
5. Signs: VIX past its peak (1993 on); VIX below VIX3M two sessions running after having been above (2007-12 on); SPY
   21-session realized volatility past its peak; of the nine first sector funds, five or more at a 63-session low, then
   none for five sessions (1998-12 on); SPY dollar volume, 5-session mean over its 252-session median, past its peak;
   BAA10Y past its peak (known the next day); first cut of the policy rate in the fall and first emergency measure;
   insider buying at its highest of the last year (IDEA-112's series, filing dates, 2006 on). Treasuries and the dollar
   are context, not signs.
6. Cause by rule: recession = an NBER recession month between high and low; tightening = DFF 50 bp or more higher at the
   high than six months before, or 50 bp or more higher at the low than at the high; shock = neither. A fall can be both.
7. For each sign and each fall: date, sessions from the final low, price above the final low, and whether a lower low
   followed.

## Limits

Description only: no average of later returns after a sign, nothing sorted by a sign, so no counted look and no trial.
No equity or yield data before 1993 (RES-001). None of the six series that wait for the owner's sign-off (BAA, AAA,
GS10, FEDFUNDS, DRTSCILM, USREC): the Baa-Aaa gap and the years before 1993 come later. No fund-flow data (ICI not
downloaded). With 14 falls every one is listed.

## How it was computed (choices the plan left open)

- VIX3M is FRED's VXVCLS: the Cboe lake holds no VIX3M.
- The rate cuts are the announcement dates of the target (federalreserve.gov), not steps in the daily effective rate.
- A close equal to the high does not move the high (the lake's SPY bar of 1998-07-20 repeats 1998-07-17).
- The insider sign is monthly: it fires at a month end whose breadth is the highest of the last twelve.
- The sector sign fires on the fifth session with no fund at a low. Sector funds have 63 sessions from 1999-03-24.
- The 1999 year-2000 lending facility is not counted as an emergency measure.
