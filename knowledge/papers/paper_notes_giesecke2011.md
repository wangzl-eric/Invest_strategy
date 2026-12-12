# Paper Notes: Giesecke, Longstaff, Schaefer & Strebulaev (2011) — Corporate Bond Default Risk: A 150-Year Perspective

- **Source:** *Journal of Financial Economics* 102(2), 233–250 (working paper 2010)
- **Venue / type:** journal article, university authors
- **Read on:** 2026-12-13. **What was read:** the abstract and published summaries only (the open copies refuse automated reading)
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** over 1866–2008 US corporate spreads were about twice the losses from default, which leaves holders about 0.8% a year.
- **Decision it changes:** treat half the spread as pay and half as the bill you will be sent later.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 4 | 3 |

_Rationale:_ independent of the AQR study by authors, data and century; we have not read its tables.

## Core focus & narrative
The authors collect 143 years of US corporate defaults and ask when defaults cluster, whether spreads foresee them, and
whether holders came out ahead.

## Methodology & assumptions
- **Data / sample:** US non-financial corporate bonds, 1866–2008, default rates and yield spreads.
- **Method:** compare average spreads with average default losses; a regime model for default waves.

## Evidence standard
- **In-sample vs OOS:** a new sample that starts 60 to 70 years before the one behind [asvanunt2017](paper_notes_asvanunt2017.md).
- **Missing for us:** standard error of the 0.8%.

## Economic mechanism
- **Type:** risk premium. Defaults come in waves, several worse than the 1930s wave, and link only loosely to recessions.

## What to watch (numbers, not adjectives)
- Spread about 2 times expected loss; about 0.8% a year on average.
- Spreads do not adjust to the defaults that follow, so a wide spread is pay for risk, not a forecast.

## Connection to our platform (required)
- **Credit sleeve (`base_book_v1`: LQD, HYG)** — *validates* — a third independent house for the same held position, after [asvanunt2017](paper_notes_asvanunt2017.md) and [ghaderi2025](paper_notes_ghaderi2025.md). Known to us by its abstract only, so it does not count towards the evidence tier.
- **EMB** — *gap* — says nothing about emerging-market sovereigns; see [meyer2022](paper_notes_meyer2022.md).
- **Failure condition in the proposal (credit stress)** — *consistent* — losses arrive in waves, so the sleeve's bad years come together.

## Competing perspectives
- The clean modern investment-grade index paid 0.5% a year since 1988 (Asvanunt & Richardson), below this paper's average.

## What to do next (learning, not trading)
- [ ] Read the tables if a library copy appears; record the standard error here.
