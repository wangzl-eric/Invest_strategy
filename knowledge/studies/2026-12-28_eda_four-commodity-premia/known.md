# IDEA-118: what the four parent cards already know

*2026-12-28 (goal G315). Copied from the linked studies, nothing computed. Results made from the CME files are named in words only; their numbers stay on the owner's Mac.*

## Which years were read, for what

| part | 1993-01 to 2010-05 (pysystemtrade) | 2010-06 to 2021-12 (CME) | counted looks so far |
|---|---|---|---|
| trend | read: [IDEA-105](../2026-12-19_eda_commodity-trend-carry/signoff_reread.md) | read by IDEA-105, as the second window | ledger 74 |
| curve | read, same study | read, same study | ledger 75 |
| trend and curve together | read, same study | read, same study | ledger 76 |
| hedgers, against a later price | **never** | **never** ([IDEA-061](../2026-12-12_eda_hedging-pressure/eda.md) read positions only) | none |
| skew | **never** | read: [IDEA-058](../2026-12-12_eda_skew-premium/eda.md) | ledger 49, 50, 51 |
| funds in a hurry | no data before 2006 | positions only: [IDEA-117](../2026-12-27_eda_hurried-funds/eda.md) | none |

Six counted looks. Four re-reads of IDEA-105 are not in the ledger and count as seen: the observation that started it (G161), its rule (G163), its less-exposure test (G178) and its monthly re-read inside the data sign-off (G197). IDEA-105's frozen rule and its unopened last run on 2022 onward stay as they are; the rule is only the second yardstick here.

## What they found

- **Trend plus curve, 1994-08 to 2010-05, monthly, after cost.** In the 77 months in which a 60/40 mix lost money it beat the same markets held long by 1.09% a month (p 0.033). Without 2008: 0.95% (p 0.061). Without 1998: 0.59% (p 0.077). Without both: 0.39% (p 0.152). So about half of it is one year. Trend alone: 0.99% (p 0.038).
- **These are months in which the mix lost, not months in which shares and Treasuries both fell.** The second kind was never read apart.
- **Trend plus curve after 2010** earned nothing on average in the CME years, and lost a little in the base book's bad months.
- **Hedgers.** Two thirds of the variance of the producers' slow ranking is a fixed order of markets, and the ranking correlates 0.85 with itself a year earlier. Before 2006 only the old report's *commercials* exist, producers and swap dealers together. In crude oil and natural gas their lean hardly moves with the producers' (weekly correlation -0.26 and 0.24).
- **Skew.** In the CME years the most negatively skewed markets did better, short of what a single look needs. The payer the papers name, a buyer of lottery tickets, left no trace in positions.
- **Joint falls, positions only, 2010-06 to 2021-12:** 12 months, counted between report days; funds took no clear side.

## What is still open, and is asked in the plan

1. Do hedgers and skew pay in 1993 to 2010 at all?
2. Which part still pays when the other three are held?
3. Does the book earn when shares and Treasuries fall *together*?
