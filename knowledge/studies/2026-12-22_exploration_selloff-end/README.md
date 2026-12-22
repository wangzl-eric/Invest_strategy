# G248: when is a sell-off over? (2026-12-22, researcher bond-state, Claude; the owner's direction DX181)

Description only: no return after a sign, no counted look, no trial, no verdict changes. Data to 2025-09-30, nothing
before 1993. The rules were fixed by the research lead before anyone looked at a sign (`exploration_plan.md`) and none
was changed. The page `2026-12-22_抛售何时结束_数据探索.html` draws the VIX day by day, so it stays on the owner's
computer; `eda.ipynb` holds the same calculations without the VIX lines.

## Answer

- **No sign told a false low from the true one on the day.** The "past its peak" signs fired before the final low in
  most falls (VIX in 12 of 14 falls, 38 firings; realized volatility 11; dollar volume 13). After the 11 false lows the
  VIX sign newly fired within ten sessions 9 times; after the 14 true lows 5 times (8 more had fired earlier and still
  stood).
- **One clean difference, on four falls only:** at the true low fewer sector funds stood at a 63-session low than at
  the low before it (4 of 4), while from one false low to the next the number never fell (0 of 7). Dollar volume was
  also lower every time (4 of 4), but lower in 4 of 7 false-to-false steps too. Found knowing which low was the last:
  a lead, not a rule. Added by the research lead after that count was known: it also holds with windows of one, two and
  six months and with the average depth, less cleanly with one year (2 of 4) or when funds within 2% of the low count
  (3 of 4). Read on the day, it showed before all four true lows (at most 11 sessions early), but also in 3 of the 7
  false stretches; on 2008-07-07 the index still had 45% to fall.
- **Use:** none of these is a switch to buy back. No first rate cut and no first emergency measure fell within ten
  sessions after a final low. The larger bond-buying announcements did come near a low (five of six within ten sessions
  of one; 2020-03-23 was the low itself), but the index made a new low after three of the six.

## Counts

14 falls of 10% or more (10 shocks, 3 with a recession, 2 with tightening; one can be both). 11 false lows, all in four
falls: 4 in 2000-02, 4 in 2007-09, 2 in 2022, 1 in 2015-16; none in the other ten. 5 credit widenings (BAA10Y).
They match the lead's counts.

| Sign | Falls with data | Fired before the low | Early firings | Newly fired within 10 sessions after the low | After false lows (fired / have) |
|---|---|---|---|---|---|
| VIX past its peak | 14 | 12 | 38 | 5 | 9 / 11 |
| VIX back below VIX3M | 9 | 7 | 40 | 5 | 3 / 7 |
| Realized volatility past its peak | 14 | 11 | 27 | 0 | 0 / 11 |
| Sectors stop making new lows | 11 | 7 | 16 | 9 | 7 / 11 |
| Dollar volume past its peak | 14 | 13 | 29 | 6 | 4 / 11 |
| Credit spread past its peak | 14 | 11 | 27 | 2 | 2 / 11 |
| First rate cut | 14 | 3 | 3 | 0 | 0 / 11 |
| First emergency measure | 14 | 4 | 4 | 0 | 0 / 11 |
| Insider buying at a year's high | 9 | 6 | 10 | 2 | 2 / 7 |

One fifth and one half in place of one third change the number of early firings, not the number of timely ones much
(page, table 3). Many early firings come in the first days of a fall, before it has reached 10% (VIX 28 of 38): rule 4
measures the rise from the price high, so a small rise given back already counts.

## Two hypotheses (not tested, not looked at here)

1. At a new low, fewer parts of the market make new lows than at the low before it: a mark of forced selling running
   out. Test on developed-market country funds inside EFA's falls.
2. "Past its peak" marks the end of the worst stretch, not the end of the fall. Test the same one-third rule inside the
   falls of investment-grade and high-yield bond funds (LQD, HYG).

Either needs a card and a plan first.

## Run it

```bash
python knowledge/studies/2026-12-22_exploration_selloff-end/selloff_end.py    # data/results.json
python knowledge/studies/2026-12-22_exploration_selloff-end/build_page.py     # the page (stays local)
python knowledge/studies/2026-12-22_exploration_selloff-end/check_page.py     # recount and every tagged number
python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_exploration_selloff-end
```

## Limits

Fourteen falls, four with false lows; every one is listed. The Baa-Aaa gap and the years before 1993 wait for the
owner's data sign-offs. No fund-flow data. VIX3M is FRED's VXVCLS. The lake's SPY bar of 1998-07-20 repeats
1998-07-17; the tie rule keeps the high on 07-17.
