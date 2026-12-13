# Paper Notes: Hurst, Ooi & Pedersen (2013) — Demystifying Managed Futures

- **Source:** *Journal of Investment Management* 11(3), 42–58, 2013 (SSRN 2324288)
- **Venue / type:** practitioner journal, authors at an asset manager (AQR) that sells trend funds
- **Read on:** 2026-03-28, re-read against the paper 2026-12-13. **What was read:** the full article with its tables
- **Surfaced in:** *Global Macro Trading* (Gliner); re-checked for the base book (`base_book_v1`, goal G125)
- **One-line claim:** a simple trend rule on 58 markets explains about half of what managed-futures funds earn, and before fees and costs it did much better than they did.
- **Decision it changes:** buy trend as a rule, not as a manager's skill; and expect the funds' Sharpe ratio, not the rule's.

> **Correction, 2026-12-13.** The earlier version of this note mixed this paper with the same authors' [century study](paper_notes_hurst2017.md). It gave "135 years", "67 markets", Sharpe ratios of 0.7 and 0.9 and an R² above 0.9. None of that is in this paper: the sample is 58 markets from 1985 to mid-2012, and the fund regressions have an R² of 0.46 to 0.64. The wrong figures had spread to the report digest, CONCEPT-009 and three idea cards, which now carry a correction too.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ transparent rule and a clean regression; the main table is before costs and fees, and the house sells the product.

## Core focus & narrative
Managed-futures funds looked like black boxes. The authors write down a trend rule anyone can run, show that it would
have earned a lot, and then regress the funds on it.

## Methodology & assumptions
- **Data / sample:** 58 futures and forwards (24 commodities, 9 equity indices, 13 bonds, 12 currencies), January 1985 to June 2012.
- **Method:** sign of the past 1, 3 and 12 months; weekly rebalancing; each position scaled to 40% volatility with a volatility estimate whose centre of mass is 60 days.
- **Key assumption:** the headline figures have no trading cost and no fee.
- **Alternative not taken:** none shown for long-only; the rule goes long and short.

## Key math

$$w_{i,t} = \mathrm{sign}\left( r_{i,t-h,t} \right) \frac{40\text{ percent}}{\hat{\sigma}_{i,t}}$$

where $r_{i,t-h,t}$ is market $i$'s past excess return over $h$ of 1, 3 or 12 months and $\hat{\sigma}_{i,t}$ its
yearly volatility. Economically: equal risk in every market, in the direction it has been going.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | What do trend funds do? | Funds do not say |
| Observable proxy | A public rule on 58 markets | The rule was chosen after 27 years of data |
| Construction | Three horizons, equal risk, all classes | Breadth does much of the work |
| Test statistic & null | Sharpe ratio; regression of fund returns on the rule | Fees and costs sit in the intercept |
| Result | Before costs and fees 1.79; commodities 1.05, bonds 1.00, currencies 0.87, equities 0.78; by horizon 1.26, 1.43, 1.52 | Near 1 after 2-and-20 fees (about 6% a year) and costs of 1% to 4% a year |
| Interpretation | Funds are trend plus fees | R² 0.46 to 0.64, so about half is something else |

## Evidence standard
- **In-sample vs OOS:** in sample, the same data as [the 2012 paper](paper_notes_moskowitz_tsmom_2012.md), by overlapping authors. It adds no independent evidence that trend pays.
- **What funds really earned:** BTOP50 index 0.50, Dow Jones Credit Suisse index 0.27, five large funds 0.49 to 0.88.
- **Regressions on the rule:** R² 0.58 (Dow Jones Credit Suisse), 0.53 (BTOP50), 0.46 to 0.64 over all; correlations 0.66 to 0.78; index intercepts −8.8% and −6.6% a year.

## Economic mechanism
- **Type:** mispricing: slow reaction, then herding. Central banks and hedgers trade against the move for their own reasons.
- **Why it should persist:** long flat periods scare investors off.

## Implementation reality
- **Costs / turnover:** costs and fees take a Sharpe ratio of 1.8 down to about 1 even on the authors' own count.
- **Decay / crowding:** the sample ends just as the weak decade starts: 0.41 after costs and fees in 2010–2016 (century study).

## What to watch (numbers, not adjectives)
- The distance between 1.79 (paper rule, no costs) and 0.27 to 0.50 (fund indices): that is the haircut to apply to any trend back-test.

## Practitioner mindset captured
- Replicate the product before you pay for it, and read the intercept.

## Connection to our platform (required)
- **Trend sleeve (`base_book_v1`)** — *validates the rule* — this is its recipe: three horizons, centre of mass 60 days, long and short. Our sleeve runs it on 18 funds instead of 58 markets.
- **Three recorded trend screens (all FAIL, 2026-10-24)** — *consistent* — our own haircut: positive, and not better than holding.
- **IDEA-013 (regress the fund first)** — *validates the method, corrects the number* — about half of fund returns, not nine tenths.

### From the first reading (*Global Macro Trading*)
- Ch2: crisis behaviour makes trend a portfolio hedge. Ch3: long histories for testing a rule (see the century study). Ch5: the moving-average idea in numbers. Ch6: how systematic funds trade.

## Critique / anti-patterns
- **Cost-blind** — in the headline table. **House interest** — yes.

## Competing perspectives
- **[huang2020](paper_notes_huang2020.md)** — most of the return comes from holding markets that rose.

## What to do next (learning, not trading)
- [ ] None. Use the century study for long-run figures and this note for the fund regression.
