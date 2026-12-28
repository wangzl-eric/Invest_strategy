# EDA — IDEA-118 four commodity premia in one book

*2026-12-28 (goal G315). Stage 1, the rows without returns, is complete. No score was set beside a later return, no position beside a later price, and no part or book has a return yet. Plan: [eda_plan.md](eda_plan.md), committed before each run · what was known before: [known.md](known.md) · code: [first_rows.py](first_rows.py), [stage1.py](stage1.py), [book.py](book.py) · numbers: `tables/`.*

**In short.** Three parts are left: trend, curve and hedgers. They are not one bet under three names: the closest pair, trend and curve, has a rank correlation of 0.35. Skew cannot be measured in the deciding window and leaves the book. The hedgers pass by one market, and not in oil or gas. The deciding window holds 21 joint falls, one above the number at which the plan would stop. Nothing stops the card at stage 1, but two of its lines were passed by one.

## 2. Implications: results

| row | line fixed before | result | numbers |
|---|---|---|---|
| `weekly_skew_stands_in` | mean monthly rank correlation 0.5 or more | **refuted**: skew leaves the book in both windows and is not replaced | made from CME settles, so the number stays on the owner's Mac; 128 months, 19 markets |
| `commercials_follow_producers` | at least 12 of 19 markets at 0.7 or more, and rank correlation 0.5 or more | **holds**, by one market | 13 of 19 follow; rank correlation 0.56 over 175 months |
| `data_suffice` | 12 markets with every part that is left in at least 80% of months; at least 20 joint falls | **not refuted, not as expected**: 21 joint falls, where 25 to 45 were expected | 100% of 184 months; never fewer than 16 markets, usually 17 |
| `commercials_are_short` | above zero in more than 50% of market-months | **holds** | 75% of 3,496; not in feeder cattle (29%), hogs (41%) and live cattle (49%) |
| `four_orders_differ` | fewer than two pairs above 0.7 | **holds** | highest trend and curve 0.35; hedgers with trend 0.24, with curve 0.09 |
| `fixed_list` | over half of the rank variance is a market's own average rank: named "a fixed list" | **no part is named** in the deciding window; hedgers would be after 2010 | trend 5%, curve 40%, hedgers 47%, skew 13%; hedgers 80% in 2011-05 to 2021-11 |
| `whole_contracts` | shown, decides nothing | as expected | made from CME settles, so only words here: see below |

A second program written apart found the same markets, correlations and shares to three digits. For the deciding window it also gave every score and volatility of every market in every month again, about 17,000 values, with no difference.

**The parts beside each other, deciding window** (mean monthly rank correlation of the scores, 1995-01 to 2010-04):

| | curve | hedgers | skew (out) | trailing volatility |
|---|---|---|---|---|
| trend | 0.35 | 0.24 | 0.10 | 0.06 |
| curve | | 0.09 | 0.24 | 0.07 |
| hedgers | | | 0.01 | 0.16 |

*How to read it.* 1 would mean two parts rank the markets the same way, 0 that they have nothing to do with each other. *What it means.* The parts are different bets, and none of them is only "buy what moves a lot". Hedgers and curve were expected at 0.2 to 0.5 and stand at 0.09. The number is not steady: it is near zero from 1995 to 2007, except in 2000 and 2001, and 0.3 to 0.5 from 2008 on. Producers who hedge for a year push the curve in the textbook story; for most of this window the two did not go together.

**Hedgers turn into a fixed list after 2010.** In the deciding window 47% of the order is each market's own average place, just under the line. In 2011-05 to 2021-11 it is 80%. A shorter window raises the share by itself, but not that far: two stretches of the same length before 2010 give 48% and 59%. After 2010 platinum, palladium, gold and silver stand on average near one end and Brent, feeder cattle, natural gas and wheat near the other. So in the second window this part is mostly one standing position, and stage 3 has to show it against its own average positions, as the plan asks.

**Whole contracts.** With the smaller contracts that exist, most positions round to zero at 100,000 dollars and the book is a different book. At 300,000 dollars it is still far from the exact one. At 1,000,000 dollars most positions can be held and what is missing is small beside the book's own risk; at the prices of 2021 Brent, gasoline, heating oil and palladium still mostly round to zero, because no smaller contract is confirmed for them.


**Hedgers, market by market** (weekly correlation of the old report's commercials with the producers, 2006-06 to 2021-12):

| follow | do not follow |
|---|---|
| rice 0.96, soybean oil 0.92, feeder cattle 0.86, soybeans 0.83, gasoline 0.82, heating oil 0.81, palladium 0.75, soybean meal 0.75, silver 0.74, corn 0.74, wheat 0.72, copper 0.71, platinum 0.70 | gold 0.69, live cattle 0.67, Brent 0.46, hogs 0.45, natural gas 0.25, **crude oil -0.40** |

*How to read it.* 1 means the old column says the same as the producers each week. *What it means.* In grains and most metals the old column can speak for producers. In crude oil it says the opposite, because swap dealers, who hedge index investors, sit in the same column. Copper and platinum pass by a hair. So before 2006 this part is "commercials", not "producers", and the page must say so.

**Joint falls, by the one definition of the plan.** 41 months from 1993-02 to 2021-12, all listed in `tables/joint_fall_months.json`.

| | months |
|---|---|
| in the first test, 1995-02 to 2010-05 | **21** (the plan expected 25 to 45 and stops below 20) |
| in the second window, 2010-06 to 2021-12 | 14 |
| marked by this definition and by SPY and IEF, 2002-08 to 2021-12 | 24 of 25 and 26; the same mark in 98.7% of 233 months |
| of the 77 down months of IDEA-105's 60/40, also a joint fall | **22** |

In 52 of the 55 other down months only one of the two fell, shares in 43 of them; in 3 neither fell by this definition. So the 1.09% a month known from IDEA-105 is mostly not about joint falls.

## Added after the run (post hoc)

- **Section 5's arithmetic for line 1 assumed about 35 joint falls. There are 21.** At 10% volatility $t = 1.65$ then needs about $1.65 \cdot 2.9\% / \sqrt{21} = 1.04\%$ in an average joint fall, not 0.8%. The line does not move. It is harder to reach than the plan said.
- **1998-07 sits on the edge.** Shares fell 1.35% and the bond made +0.003% by the plan's definition, so it is not among the 21. With a coupon of one twelfth of a year the bond lost 0.006% and it would be the 22nd. No other month of the 41 changes. The definition stays; stage 2 shows the joint-fall lines both ways.
- **No joint fall of the list lies in 1998**, so in the joint falls "without 1998" (line 2) changes nothing in the version that decides. It bites only on the mean of all months, and in the version with 1998-07.
- **Four of the 21 fall in 2009 and one in 2008**, so line 2 (without 2008) does not remove the crisis: 2009-01 and 2009-02 stay in.

- **Two lines of stage 1 passed by one**: 13 markets with a line of 12, 21 joint falls with a line of 20. Neither line moves. A reader should take the hedger part and the count of months as thin.
- **An owner "no" to hedgers now stops the card.** Skew is out, so only trend and curve would be left, and that is IDEA-105's own question.

## Data limits

- Rice has no curve score in the deciding window: the source has a second contract price for it only every other month. Copper starts in 1995-10, so it enters all parts in 1996. Brent has no commercials before 2010-06, palladium has gaps from 2000 to 2002.
- Eight month-end prices out of about 3,900 equal the month before, one each in eight markets, in different years. No market stands still for longer.
- For the second window a settle counts from the day it was published. The last day of 2021 was published in 2022 and is not used.

- Yields are dated by the day they were observed, as the plan says. SPY starts on 1993-01-29.
- The skew row uses 2010 to 2021, the only years with daily prices that may be read. Whether weekly returns did better before 2010 cannot be known.

## 7. Predictive looks

Predictive looks: 0

## 8. Recommendation

Recommendation: narrow

Reason: by the plan's own rule the book is now three parts, trend, curve and hedgers. Two of them were read on these years before. The hedger part is the only new one, and it needs the owner's own yes, because it sets positions against later prices. With that yes the question is still worth asking once: does standing opposite hedgers add anything to trend and curve? Without it nothing new is left and the card stops.

Lead decision: pending
