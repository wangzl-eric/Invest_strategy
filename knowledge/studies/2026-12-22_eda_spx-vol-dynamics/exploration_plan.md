# G251 exploration: how implied and realized volatility of the S&P 500 move together

2026-12-22, researcher bond-state (Claude). Panel list, committed before any panel is computed.
Task: lead plan `2026-12-22_G248-G252_market_and_cross_card_explorations.md`, section G251, from the owner's question
of 2026-12-22 about the dynamics of implied (IV) and realized (RV) volatility on SPX options.

An exploration (DX178, DX179): no card, no trial, no counted look. Nothing here sorts a tradable asset's later
return, or a later seller's payoff, by something known before it. Such an idea is written down and not run.
Descriptive data end at 2025-09-30.

## Definitions, fixed now

- **ES implied**: 30-calendar-day at-the-money vol of E-mini options (`atm_iv_30`), in vol points, on its session
  (`reference_date`). Read from the recorded `features/options/iv_cm/cme_es/1d` (implied columns only).
- **RV past**: 21 sessions ending that day, $\sqrt{252 \cdot \text{mean}(r^2)}$ of the ES held contract
  (`options.features.es_realized_vol` on main, corrected under G111). What the market had seen.
- **RV next**: the same over the 21 sessions after the day. What the insurance seller paid. Never mixed with RV past.
- **Gap** = implied minus RV next. Above zero: the seller came out ahead. Below zero: the buyer did.
- **Long view**: FRED VIXCLS against SPY's 21-session RV, 1993-01 on. VIX in tables and quarterly averages only.
- **Monthly observation**: the first session of each month, checked against the XNYS calendar (`exchange_calendars`).
  Shares, means and quantiles use these only; the number of months is stated.
- **Largest episodes**: every tail or lead-lag number is shown with and without 2020-02-20 to 2020-04-30, and for the
  series from 1993 also without 2007-06 to 2010-12. Under 1,000 observations the tail is the worst 5%, never 1%.

## Panels

1. **Level and gap.** IV, RV past, RV next, gap; share of months in which the buyer came out ahead; quantiles and
   skew of the gap, its worst 5% beside the median. The same from 1993 with VIX and SPY. A robustness row with RV
   next over 30 calendar days. 1b: share of ES realized variance that comes overnight and in the day session.
2. **Who moves first.** Every ES day of -3% or worse, dates listed. Average paths of IV and RV past from 5 sessions
   before to 60 after, for all such days and for the first of each cluster (none in the 21 sessions before). Sessions
   until IV is under RV past, and until IV is back to its level of the day before. Half-life of each: after the peak
   on those paths, and from an AR(1) of the monthly observations (IV, and non-overlapping monthly RV). Change of IV
   per 1% down day and per 1% up day (same-day regression, Newey-West errors). No index return after the event.
3. **Term structure.** 90 minus 30 days; share of days inverted; length of each inversion; RV during it.
4. **Skew.** 25-delta put vol minus 25-delta call vol, and divided by at-the-money vol; does it rise with the level;
   before 2017, 2017 to 2021, 2022 on.
5. **Worst ten months for the seller** (by the gap): IV at the start, RV next, gap, the worst ES day of the month,
   the session at which IV first reached the month's RV next, IV's peak and its session, and what happened.
6. **Business cycle.** Quarterly VIX, VIX minus RV, NBER recessions with announcement dates, BAA10Y, CPI year-on-year
   above and below 3% (a label of the period, not known at the time).
7. **Beside Treasuries.** OZB at-the-money implied vol against ZB realized vol (IDEA-080's daily file), the same
   table as panel 1 on the same months: gap, gap divided by its standard deviation, IV over RV, share of months for
   the buyer. Which insurance is dearer for its risk.
8. **What the cards already know**: IDEA-047, 048, 052, 079, 080, 087, 088, 089, 093, 094, 108, one line each, quoted.
   No recorded look is run again.

## Output

`scripts`: `explore_spx_vol.py` (computes, saves results), `build_page.py` (page). Results and any CME-derived number
in `data/` of this folder, kept out of git. Page in `~/PA Investment/研究报告`, in Chinese. Repo: the scripts,
`study.yaml`, `findings.yaml` with rounded summary numbers only if the lead agrees. At most two hypotheses.

## Deviations

- **2026-12-22, a daily-move line was computed and is off the page.** Panel 2 also got the root mean square of each
  day's own move after the tail days, annualised, because a trailing 21-session figure cannot show who moves first.
  It was not in the list above, and it is what a seller of insurance would have paid after a crash day, which the plan
  excludes. The researcher (bond-state) and the research lead have both seen it: in the first sessions after a
  cluster starts, the seller's realized volatility was above the implied volatility of the day (the figures are not
  written here: they rest on CME settles, whose terms are not on file). **A later card on selling after a crash starts
  with one look already used.** The line was removed from the script and is not on the page.
  Lead's decision, 2026-12-22.
- **Panel 1b** uses SPY's open and close from 1993 (signed-off bars), not ES 1-minute bars (lead, 2026-12-22).
- **Inputs.** The implied columns are read from `iv_cm` (the recorded file), not `iv_cm_v2` as the lead's plan named:
  v2 comes from an unmerged commit and is not in the data ledger; its implied columns are identical.
- **Added after the first results (description only, no sorting by anything known before).** (a) Panel 1: implied and
  next realized also in variance terms (root of the mean square), because in vol points a variance price such as VIX
  sits above average realized volatility even when it is fair. (b) Panel 6: a same-month regression of the change in
  VIX on the month's SPY return and the changes of BAA10Y and the 10-year yield, and on the SPY return alone. (c) Panel 6: the inflation split shows
  only what was known in the month (VIX, trailing realized), never what the seller got afterwards, since inflation is
  known at the time; NBER dates are not, so the recession split shows both.
- **FRED** is read from the signed-off lake files (observation dates), not through `get_data`.
- **One hypothesis, not two**, is on the page (H1: the premium sits in the puts, not at the money).
- **Reserved year asked for, then removed.** Earlier runs on 2026-12-22 asked for BAA10Y from 1992-01-01, and 1992 is
  inside RES-001. Those values were loaded and dropped when the months were aligned (the sample starts in 1993): none
  was printed, drawn or saved. The read now starts in 1993; all saved results are unchanged.
