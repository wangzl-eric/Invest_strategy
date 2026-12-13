# Paper Notes: Thornton & Valente (2012) — Out-of-Sample Predictions of Bond Excess Returns and Forward Rates: An Asset Allocation Perspective

- **Source:** *Review of Financial Studies* 25(10), 3141–3168; read as St. Louis Fed Working Paper 2010-034B
- **Venue / type:** journal article, central-bank and university authors
- **Read on:** 2026-12-13. **What was read:** the working paper in full
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125), as the case against the carry sleeve
- **One-line claim:** forward rates look good at predicting US bond returns inside the sample; an investor who used them from 1970 to 2010 did worse than one who assumed no prediction.
- **Decision it changes:** do not pay for US duration timing; pay for holding duration.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 4 | 4 |

_Rationale:_ no product, a fair test in an investor's terms, and the US market we trade; signals are close to ours but not the same.

## Core focus & narrative
Two famous models (Fama–Bliss, one forward spread per maturity; Cochrane–Piazzesi, all forwards together) explain a good
part of yearly bond returns after the fact. The authors put each in the hands of an investor who only knows the past.

## Methodology & assumptions
- **Data / sample:** US zero-coupon bonds of one to five years, June 1952 to December 2010, monthly with one-year returns; forecasts from 1970.
- **Method:** forecasts from a growing or a rolling window; mean–variance weights across two- to five-year bonds; compare with "returns are their average".
- **Key assumption:** the investor's risk aversion and weight limits are the usual ones.

## Key math

$$\sum_t \left[ (R^{F}_t - \Phi) - \frac{\rho}{2(1+\rho)} (R^{F}_t - \Phi)^2 \right] = \sum_t \left[ R^{A}_t - \frac{\rho}{2(1+\rho)} (R^{A}_t)^2 \right]$$

where $R^{F}$ is the gross yearly return of the portfolio that uses forward rates, $R^{A}$ that of the portfolio that
assumes no prediction, $\rho = 5$ the risk aversion and $\Phi$ the fee that makes the two equally good (our letters).
Economically: what the investor would pay each year to be given the model. Every fee in the main table is negative,
−0.1% to −2.2% a year: one would have to be paid to use the signal.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Does bond predictability make money? | Fit is not money |
| Observable proxy | Forward spreads | Slope of the curve in another dress |
| Construction | Real-time forecasts into weights | Estimation error enters, as in life |
| Test statistic & null | Sharpe ratio and fee against the average | |
| Result | Growing window: average 0.464, Fama–Bliss 0.211, Cochrane–Piazzesi 0.272 | Rolling window 0.304, 0.261, 0.304 |
| Interpretation | No value for this investor | Only the 1970s favour the models |

## Evidence standard
- **In-sample vs OOS:** the point of the paper: 41 years out of sample.
- **By decade (average, then Fama–Bliss):** 1970s −0.137 and −0.045; 1980s 0.385 and 0.199; 1990s 0.541 and 0.371; 2000s 0.856 and 0.460.

## Economic mechanism
- **Type:** after 1980 the term premium was paid for holding; the signal told the investor to step aside too often.

## What to watch (numbers, not adjectives)
- The gap turns in the signal's favour when holding bonds loses (the 1970s). A repeat of 2022 would help the signal's record.

## Practitioner mindset captured
- Convert every forecast into a portfolio and let it race against ignorance.

## Connection to our platform (required)
- **Duration-carry sleeve (`base_book_v1`)** — *challenges* — same country, same family of signal, and no gain over holding.
- **`duration_carry_ts_idea049` (PASS, then no-go)** — *consistent* — the score of 0.223 against 0.180 for always holding is the same picture on 2004–2020 data.
- **`duration_carry_xs_idea049` (FAIL)** — *consistent* — ranking maturities by carry did not pay either (rank IC −0.064).
- **Rates sleeve** — *validates* — the winner of this paper is the plain holder.

## Critique / anti-patterns
- **Regime-narrow evidence** — 30 of the 41 years are falling yields, which favours holding. The sample before 1970 is used up by the estimation.

## Competing perspectives
- **[baltussen_martens_penninga2021](paper_notes_baltussen_martens_penninga2021.md)** — six countries, 1950 on, a signal measured against its own history: 0.50.

## How to validate or challenge
Extend the decade table with 2011–2025; the 2020s are the first decade since the 1970s in which holding lost.

## What to do next (learning, not trading)
- [ ] None. Standing counter-example for US curve timing.
