# EDA plan — IDEA-009 A hedge pays better the longer the crash lasts

*Written 2026-12-23 (session explore-idea009, goal G279). Committed **before** any data of this study is read (DX42,
design §3a step 3). Anything added after the first data run goes into `eda.md` marked post hoc, never back into this
plan.*
*Data: lake only, cut at 2025-09-30. Role of the card: risk. A study of about fourteen events, not a screen: no spec is
written or run.*

**What was already seen before this plan.** Two earlier studies printed much of the event list, so this plan is not blind:

- The falls of the S&P 500 (SPY) since 1993: their dates, depths and lengths ([selloff-end](../2026-12-22_exploration_selloff-end/),
  [tail hedge](../2026-12-11_eda_tail-hedge/eda.md)).
- Over the all-time-high falls from 2007 on: TLT, GLD and the dollar index above cash (TLT +22.9% in 2007-09, +14.2% in
  2020, -30.4% in 2022; GLD +21.8%, -3.7%, -8.4%; dollar +16.1%, +7.1%, +10.7%).
- The 126-session trend of SPY was negative before the low in 4 of 4 slow falls and 3 of 6 fast ones.
- Not seen: what the recorded trend books earned over each fall, their stock position day by day, how the ranking by
  length changes when one fall is left out, yields over the falls of 1997 to 2002, the pay outside falls, IEF and SHY by fall.

**Definitions fixed now.**

- *A fall:* SPY's close, from a 252-session high, counted once 10% below it, over at the next 252-session high (the rule of
  the selloff-end study, `falls`, imported and not rewritten). *Length:* sessions from the high to the low. *Speed:*
  depth over length. The high and the low are known only afterwards; they date the event and are never a signal.
- *Fast:* 63 sessions or fewer. *Slow:* 127 or more. *Middle:* in between (the cut points of the tail-hedge study).
  Reported beside it: the rank over all falls, which needs no cut points.
- *Protections:* cash (DTB3); SHY, IEF, TLT; GLD; the broad dollar index DTWEXBGS; the slow trend book
  (`tsmom_12_1_track_a`: 12-month momentum without the last month, 18 ETFs, traded every 21 sessions); the faster trend
  book (`ewmac_multi_track_a`: moving-average pairs from 8 against 32 to 64 against 256 days) with
  `breakout_multi_track_a` (20 to 320 days) as its check; the saved long-or-flat switch on SPY in 60/40
  (`cond_trend_gate_6040_equity_leg`, gated minus ungated). All trend numbers come from the saved files of recorded runs;
  nothing is run again.
- *Pay over a fall:* the compounded return above cash from the close of the high to the close of the low. Cash is
  shown as its own return. DTWEXBGS is an index, not a fund: its change earns no interest, so no cash is taken off, and it
  is read on the day it describes (it is published one business day or more later: a fact for a signal, not for a
  description).
- *Dating of the trend books:* the saved return of day *t* runs from the open of *t-1* to the open of *t*. Over a fall
  the days used are high+2 to low+1 (open after the high to open after the low). The other alignment, high+1 to low, is
  shown beside it, and SPY itself on both, because the open after a low can jump.
- *Same volatility:* every protection scaled by one number to 10% a year over its own days in 2006-01 to 2025-04 (the
  common window). Display only: the number uses the whole window.
- *Per 100 lost:* the pay divided by the size of SPY's loss above cash over the same days.
- *One fall moves the answer:* every mean and rank is recomputed with each fall left out in turn; the range is printed.

**What cannot be read.** 1987 is inside a reserved window (US shares and Treasury yields 1970 to 1992, RES-001), and SPY
starts on 1993-01-29: the fastest crash is missing, and its absence is stated, not filled. Before 2002-07 there is no
Treasury ETF, before 2004-11 no gold ETF, before 2006-01 no DTWEXBGS and no trend book. For the falls of 1997 to 2002
only cash and the change of Treasury yields (DGS2, DGS5, DGS10, in basis points) are shown, never turned into a made-up
fund return. So the claim about pay rests on the falls since 2007.

## 1. Economic chain

- **Who:** holders of a trend rule who treat it as crash insurance, against the buyers and sellers of assets who move
  slowly. The rule owns what has gone up over its lookback, so on the day of a market high it is long shares together with
  everybody else.
- **Pressure:** the rule turns only when the fall fills enough of its lookback. The 12-month rule also skips the last 21
  sessions and trades every 21. Until then its stock position adds to the loss.
- **Trace:** the stock position of the trend book is above zero at every high, crosses zero after a delay set by the
  rule and not by the crash, and the stock part of its return is negative before the crossing and positive after it.
- **Returns:** over the same days, the trend books pay in long falls and lose in short ones. For a protection that has
  no delay (Treasuries, gold, the dollar) nothing in this chain says that length should matter; there the cause of the fall
  should decide.

## 2. Implications

Counts are over the falls since 2006, for which a trend book exists (nine by the earlier list: four fast, two middle, three
slow).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `long_shares_at_the_high` | who | The trend books own shares on the day of the high | Saved positions of the slow and the faster book: net weight of SPY, IWM, EFA, EEM, EWJ held at the close of the high, per fall | above zero in 8 of 9 or more, both books | above zero in 5 of 9 or fewer in either book | descriptive |
| `turns_only_in_slow_falls` | pressure | The delay is set by the rule: only long falls outlast it | First session after the high on which the slow book's held net stock weight is below zero, against the session of the low; the same for the faster book | slow book: turned before the low in 3 of 3 slow falls and in at most 1 of 4 fast ones | turned before the low in 2 or more fast falls, or in 1 or fewer slow ones | descriptive |
| `stock_part_changes_sign` | trace | The stock part of the slow book loses in fast falls and gains in slow ones | Saved positions times the saved open-to-open returns, five stock ETFs, summed over the days of each fall (book weights as saved) | mean below zero in fast falls and above zero in slow ones | the slow mean at or below the fast mean | descriptive |
| `trend_pays_more_in_long_falls` | returns | The card's claim for trend: the pay rises with the length | Slow book, pay over each fall at 10% volatility: mean of slow minus mean of fast, and the rank correlation with length, each with every fall left out in turn | both above zero whichever fall is left out | the full difference or the full rank correlation at or below zero | descriptive |
| `faster_rule_pays_in_faster_falls` | returns | A shorter delay moves the line: the faster book does better than the slow one in fast falls | Mean pay over the fast falls at 10% volatility, faster minus slow book; breakout as a check | above zero, and above zero in most fast falls | at or below zero | descriptive |
| `length_ranks_every_hedge` | returns | The claim as worded, for a hedge of any kind: length also ranks the pay of Treasuries, gold and the dollar | IEF, TLT, GLD and DTWEXBGS at 10% volatility: slow minus fast mean and the rank correlation with length, every fall left out in turn | not expected by the chain; the wording needs both above zero for 3 of the 4 | both above zero for 1 of the 4 or none | descriptive |
| `cause_decides_treasuries` | trace | For Treasuries the cause decides, not the length | All falls since 1993: change of the 10-year yield from high to low, by whether CPI inflation in the month of the high was above 4%; and the share of falls in which the yield went down, by length | yield down in 80% or more of the falls with inflation at 4% or lower, up in those above | yield down in fewer than 60% of the falls with inflation at 4% or lower | descriptive |
| `inside_a_month_no_help` | failure:vol_spike | A crash that ends within 25 sessions is over before the slow book has turned | Falls of 25 sessions or fewer since 2006: held net stock weight at the low, and the pay. The regime series `vol_spike` is one session late, so the share of days with the VIX at 1.5 times its 21-day low is counted from the VIX's own dates and given as a group average only | weight above zero at the low and pay below zero in each | pay above zero in each | descriptive |
| `rebound_takes_it_back` | failure:bear_rebound | After the low, the turned position loses on the way up | From the low to the first close that has won back half of the fall, same day conventions: pay of both books, per fall; and the mean same-day pay on `bear_rebound` days against all other days | below zero after the slow falls, and lower on `bear_rebound` days than on others | pay above zero after 2 or more of the 3 slow falls | descriptive |

How the verdict is read (fixed here). The card's claim splits in two:

1. **For trend rules:** supported if `turns_only_in_slow_falls` and `trend_pays_more_in_long_falls` hold; refuted if either is
   refuted.
2. **For a hedge of any kind:** the wording of the card stands only if `length_ranks_every_hedge` holds.

If 1 holds and 2 is refuted, the useful part is a rule about trend books only (narrow, or a condition for how a book mixes
its protections). If 1 fails, the mechanism is not what the card says. Because the length of a fall is unknown while it
lasts, a supported claim is a rule for design and expectation, not a trade: the recommendation has to say what somebody
would do differently.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage, gaps, duplicates and outliers of the ETFs, DTB3, DGS2, DGS5, DGS10,
  DTWEXBGS; the saved trend returns against the rebuild from saved positions; the dates each input starts.
- **P4 events, regimes and change over time** — required: the falls are the events. One line per fall for every protection;
  the trend books' stock weight at the fixed event list (`events.yaml`; the weight only, no return after an event); pay by
  decade and by calendar year; the stock and bond correlation inside each fall.
- **P8 redundancy** — required: correlation of the protections with each other, of the slow with the faster books, and of a
  fall's length with its depth, recession and inflation (what else length could stand for).
- **P2 linear relation (beta ± NW SE)** — used: beta of each protection to SPY, same day, over the common window.
- **P3 tails (exceedance correlation, tail beta)** — used: mean of each protection in SPY's worst tenth of months, and the
  correlation inside them.
- **P5 multi-asset rotation** — not used: the card ranks events, not assets.
- **P6 futures curve** — not used: ETFs and FRED only.

## 4. P7 predictive looks (counted; at most 3)

Declared so that the question is on record; **none is released, none is run in this study**.

- P7-1: once SPY has closed 10% below its 252-session high, does the number of sessions since that high tell the next month's return of the slow trend book above cash, horizon 21 sessions, time_series
- P7-2: does the slow trend book's net stock weight at a month-end tell the next month's return of SPY above cash, horizon 21 sessions, time_series

## 5. Not covered

- Options and VIX products: priced from exchange data, and studied in the tail-hedge card (IDEA-085).
- A single-speed fast trend book (for example 20 days only): no such run is saved, and none is made here.
- Costs of holding each protection beyond the pay outside falls (fees are inside the ETF returns; the trend books are
  shown before trading costs, with the net line beside them).
- Falls before 1993: reserved or absent.
