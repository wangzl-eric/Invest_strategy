# Paper Notes: Gorton & Rouwenhorst (2006) — Facts and Fantasies about Commodity Futures

- **Source:** *Financial Analysts Journal* 62(2), 2006, 47–68, DOI 10.2469/faj.v62.n2.4083
- **Venue / type:** journal article, university authors (Wharton and Yale)
- **Read on:** 2026-03-28, re-read against the paper 2026-12-13. **What was read:** the full article in an open copy
- **Surfaced in:** *Global Macro Trading* (Gliner); re-checked for the base book (`base_book_v1`, goal G125)
- **One-line claim:** an equal-weight basket of up to 36 commodity futures earned 5.2% a year over bills from 1959 to 2004, as much as US stocks for about the same risk, and moved against both stocks and bonds.
- **Decision it changes:** if a book wants a commodity premium, it must hold the basket.

> **Correction, 2026-12-13.** The earlier version said that the roll yield is "the dominant performance driver" and that the basket's return comes "from roll yield and collateral". The paper says the opposite: rolling a contract is not a source of return, and the slope of the curve (the basis) is not a return in itself but a hint at the size of the premium. The figure "about 5% real" was the return over bills (5.23%).

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 3 |

_Rationale:_ careful data with dead contracts included; a basket that six funds cannot copy.

## Core focus & narrative
Little was known about futures on commodities as an investment. The authors build an equal-weight index from 1959 and
clear up what it is (pay for price risk) and is not (a bet on rising prices, or a gift from rolling).

## Methodology & assumptions
- **Data / sample:** 9 futures at the start and 36 at the end, July 1959 to December 2004, monthly.
- **Method:** equal weights, monthly rebalancing, full collateral in bills; excess return over bills.
- **Key assumption:** no trading costs.

## Key math

$$E\left[ R^{\mathrm{futures}} \right] = \frac{E[S_T] - F_{0,T}}{F_{0,T}}$$

where $F_{0,T}$ is today's futures price and $E[S_T]$ the expected spot price when it ends (our notation). Economically:
the buyer earns the gap between the futures price and the expected spot price. An expected fall or rise in the spot
price is already in the futures price and earns nothing.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Are buyers of futures paid for taking price risk? | Keynes: hedgers pay them |
| Observable proxy | Excess return of futures | Not the spot index |
| Construction | Equal-weight basket, rebalanced | The rebalancing adds return of its own |
| Test statistic & null | Mean, $t$ | One sample with the 1970s in it |
| Result | 5.23% a year, sd 12.10, $t$ 2.92, Sharpe 0.43; stocks 5.65% and 0.38; bonds 2.22% and 0.26 | |
| Interpretation | Equity-sized premium with other timing | Erb & Harvey read the same data otherwise |

## Evidence standard
- **In-sample vs OOS:** the discovery sample. Out of sample: [bhardwaj2015](paper_notes_bhardwaj2015.md) and [janardanan2026](paper_notes_janardanan2026.md) (same house), [levine2018](paper_notes_levine2018.md) (another house).
- **Across commodities:** the half with the higher basis beat the other half by 10.04% a year ($t$ 5.15, Sharpe 0.76).

## Economic mechanism
- **Type:** risk premium paid by producers and stockholders. Higher when stocks are low and the curve slopes down.
- **Inflation:** positive correlation with inflation, most over longer horizons; stocks and bonds have a negative one.

## What to watch (numbers, not adjectives)
- The basis tells which commodities pay more. It does not tell whether the basket pays.

## Practitioner mindset captured
- Separate what you are paid for (risk) from how you hold it (rolling, collateral).

## Connection to our platform (required)
- **Commodity sleeve (`base_book_v1`)** — *challenges* — equal weight on 36 futures against inverse volatility on six funds, a third of it bullion.
- **`commodity_carry_xs_idea053` (FAIL)** — *challenges our test's breadth* — the 10% spread came from 18 against 18 commodities; we ranked five funds.
- **Earlier advice in this note ("only go long in backwardation")** — *withdrawn* — it rested on the roll-yield reading.

### From the first reading (*Global Macro Trading*)
- Ch10: commodity supply, demand and the curve. Ch4: commodities as an asset class of their own. Ch6: the basis as a ranking signal.

## Critique / anti-patterns
- **Cost-blind** — yes. **In-sample storytelling** — little; the mechanism came first (1930).

## Competing perspectives
- **[erb_harvey2006](paper_notes_erb_harvey2006.md)** — the same issue of the journal, the other reading.

## What to do next (learning, not trading)
- [ ] None.
