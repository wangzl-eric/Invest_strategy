# EDA — IDEA-118 four commodity premia in one book

*2026-12-28 (goal G315). Only what the lead released first: two stand-in rows and the calendar of joint falls. No commodity return was set beside a score, no position beside a later price. Plan: [eda_plan.md](eda_plan.md), committed before this run · what was known before: [known.md](known.md) · code: [first_rows.py](first_rows.py).*

**In short.** Skew cannot be measured in the deciding window and leaves the book. The hedgers can, but only just, and not in oil or gas. The deciding window holds 21 joint falls, one above the number at which the plan would stop. What is left is IDEA-105's trend and curve plus one new part.

## 2. Implications: results

| row | line fixed before | result | numbers |
|---|---|---|---|
| `weekly_skew_stands_in` | mean monthly rank correlation 0.5 or more | **refuted**: skew leaves the book in both windows and is not replaced | made from CME settles, so the number stays on the owner's Mac; 128 months, 19 markets |
| `commercials_follow_producers` | at least 12 of 19 markets at 0.7 or more, and rank correlation 0.5 or more | **holds**, by one market | 13 of 19 follow; rank correlation 0.56 over 175 months |

A second program written apart found the same 13 markets, the same correlations and the same skew number to three digits.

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
- **Four of the 21 fall in 2009 and one in 2008**, so line 2 (without 2008) does not remove the crisis: 2009-01 and 2009-02 stay in.

## Data limits

- Yields are dated by the day they were observed, as the plan says. SPY starts on 1993-01-29.
- The skew row uses 2010 to 2021, the only years with daily prices that may be read. Whether weekly returns did better before 2010 cannot be known.
- The other rows of stage 1, among them whether the parts are one bet under several names, are not run.

## 7. Predictive looks

Predictive looks: 0

## 8. Recommendation

Recommendation: narrow

Reason: by the plan's own rule the book is now three parts, trend, curve and hedgers. Two of them were read on these years before. The hedger part is the only new one, and it needs the owner's own yes, because it sets positions against later prices. With that yes the question is still worth asking once: does standing opposite hedgers add anything to trend and curve? Without it nothing new is left and the card stops.

Lead decision: pending
