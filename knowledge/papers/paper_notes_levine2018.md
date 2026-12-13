# Paper Notes: Levine, Ooi, Richardson & Sasseville (2018) — Commodities for the Long Run

- **Source:** *Financial Analysts Journal* 74(2), 2018, 55–68, DOI 10.2469/faj.v74.n2.4
- **Venue / type:** journal article, authors at an asset manager (AQR) and New York University
- **Read on:** 2026-03-28, re-checked 2026-12-13. **What was read:** the abstract and published summaries only
- **Surfaced in:** *Global Macro Trading* (Gliner); re-checked for the base book (`base_book_v1`, goal G125)
- **One-line claim:** an index of commodity futures has had positive returns over bills on average since 1877, in good and bad economic times alike, and spot prices explain most of the difference between them.
- **Decision it changes:** with the Yale studies, this makes the premium of a **broad futures basket** documented by two separate houses.

> **Correction, 2026-12-13.** The earlier version had the wrong title ("A Century of Commodity Returns") and described a four-factor model (carry, momentum, value, seasonality) on 230 markets with Sharpe ratios. The paper is about the long-run return of commodity futures indices. Those figures are removed.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 4 | 3 |

_Rationale:_ own data set of daily futures prices; abstract level only.

## Core focus & narrative
Commodity futures entered portfolios around 2004 on a 45-year record and then did badly. The authors go back to daily
Chicago prices from 1877 and ask what an investor in a basket was paid, and when.

## Evidence standard
- **In-sample vs OOS:** eighty years before the sample of [gorton2006](paper_notes_gorton2006.md); authors and data separate from [janardanan2026](paper_notes_janardanan2026.md).
- **Where the return comes from:** both the roll (carry) and spot moves; the difference between inflation, deflation, boom and bust comes mostly from spot moves.

## Economic mechanism
- **Type:** risk premium, paid by hedgers; larger when the curve slopes down.

## Connection to our platform (required)
- **Commodity sleeve (`base_book_v1`)** — *challenges* — the evidence is for a basket of futures. Our sleeve is a third bullion and four fund lines.
- **`commodity_carry_xs_idea053` (FAIL)** — *neutral* — the paper links basket returns to the average slope over time, not to ranking five funds.

### From the first reading (*Global Macro Trading*)
- Ch10: commodities as an asset class. Ch3: long samples.

## Competing perspectives
- **[erb_harvey2006](paper_notes_erb_harvey2006.md)** — the average single commodity paid nothing.

## What to do next (learning, not trading)
- [ ] Read the return table and add mean, volatility and $t$ here.
