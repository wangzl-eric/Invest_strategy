# Paper Notes: Janardanan, Qiao & Rouwenhorst (2026) — An Index of Commodity Futures Returns Since 1871

- **Source:** working paper, January 2026 (SummerHaven Investment Management, City University of Hong Kong, Yale)
- **Venue / type:** book-chapter style working paper; one author's house runs commodity indices
- **Read on:** 2026-12-13. **What was read:** the full paper
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** an equal-weight basket of all US commodity futures, dead contracts included, earned 5.4 to 5.5% a year over bills from 1871 to 2025, close to US stocks' 6.6%.
- **Decision it changes:** if you want the commodity premium, hold many futures in equal amounts; do not buy a few metals.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 3 |

_Rationale:_ the longest record and free of survivor bias; a house with a product, and a basket we cannot copy with six funds.

## Core focus & narrative
Is the commodity futures premium of 1959–2004 (Gorton & Rouwenhorst) an accident of that sample? The authors go back
to newspapers and exchange yearbooks, collect 230 contracts including those that died, and extend the index by ninety
years at one end and twenty at the other.

## Methodology & assumptions
- **Data / sample:** 230 US contracts, 1871–2025, monthly.
- **Method:** nearest contract, rolled before expiry, equal weight, rebalanced monthly, fully backed by bills.
- **Key assumption:** old prices could be traded; no costs.
- **Alternative not taken:** production weights, which would be mostly energy and grain.

## Key math

$$R^{\mathrm{excess}}_{t} = \frac{F_{t,T} - F_{t-1,T}}{F_{t-1,T}}, \qquad R^{\mathrm{total}}_t = R^{\mathrm{excess}}_t + r_t$$

where $F_{t,T}$ is the price at $t$ of the contract that ends at $T$ and $r_t$ the bill return on the collateral.
Economically: the excess return is pay for carrying the price risk that producers and stockholders shed. The bill part
is your own money's interest and no premium.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is bearing commodity price risk paid? | Spot prices alone do not answer it |
| Observable proxy | Futures returns over bills | Dead contracts must be in |
| Construction | Equal weight, monthly rebalance | Part of the return comes from rebalancing itself |
| Test statistic & null | Mean, Sharpe, by 52-year part | No costs |
| Result | 5.5% arithmetic (4.5 geometric), volatility 14.3%, Sharpe 0.38; stocks 6.6%, 0.41; spot prices 3.2%, 0.22 | Holds in all three parts |
| Interpretation | A premium beyond spot price rises | The roll itself cost money on average |

## Evidence standard
- **In-sample vs OOS:** 1871–1922 5.1% (0.31), 1923–74 6.9% (0.48), 1975–2025 4.3% (0.37; stocks 0.57). About 110 of the 155 years lie outside Gorton & Rouwenhorst's sample.
- **Independence:** one author is the same as in that paper, so the two count as **one** house. The second house is [levine2018](paper_notes_levine2018.md).

## Economic mechanism
- **Type:** risk premium: hedgers (producers, holders of stocks) pay buyers to take price risk.
- **Not the mechanism:** the roll. The average roll yield is negative over the 155 years and the premium is there all the same.

## Implementation reality
- **Costs / turnover:** left out; monthly rebalancing of dozens of contracts is for an institution.
- **Decay / crowding:** the last fifty years are the weakest third.

## What to watch (numbers, not adjectives)
- Commodities beat stocks in about 43% of years. Breadth (dozens of contracts) is the load-bearing choice.

## Practitioner mindset captured
- Put the dead contracts back in before you believe a long average.

## Connection to our platform (required)
- **Commodity sleeve (`base_book_v1`: GLD, SLV, USO, CPER, DBA, GSG at inverse volatility)** — *challenges* — not the same position. Weights-only read of 242 month-ends (2005–2025): gold and silver take 41% of the sleeve on average, 34% since all six funds trade (2012). GLD and SLV hold metal, not futures, so that part earns no futures premium and no bill return. The rest is four funds, not dozens of contracts.
- **`commodity_carry_xs_idea053` (recorded FAIL)** — *neutral* — it ranked funds by the roll; this paper says the premium of the basket does not come from the roll.
- **Data** — *gap* — our CME chains (pysystemtrade, Databento) hold perhaps thirty commodity roots; a broad equal-weight basket could be computed there as a benchmark.

## Critique / anti-patterns
- **Cost-blind** — yes. **House interest** — yes, in commodity indices.

## Competing perspectives
- **[erb_harvey2006](paper_notes_erb_harvey2006.md)** — the average single commodity earned nothing; the basket's return is the gain from rebalancing.
- **[gorton2006](paper_notes_gorton2006.md)** — the original; **[bhardwaj2015](paper_notes_bhardwaj2015.md)** — its ten-year follow-up.

## How to validate or challenge
Build the equal-weight basket from the verified futures chains and compare its excess return with GSG's; it needs the lead's go, and it is a benchmark, not a trial.

## What to do next (learning, not trading)
- [ ] Put the choice "broad basket or no commodity sleeve" to the lead before the base book's first run.
