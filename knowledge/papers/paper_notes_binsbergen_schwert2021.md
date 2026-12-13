# Paper Notes: van Binsbergen & Schwert (2021) — Duration-Based Valuation of Corporate Bonds

- **Source:** working paper, 30 August 2021 (Wharton); published with Y. Nozawa in *Review of Financial Studies* 38(1), 2025, 158–191
- **Venue / type:** journal article, university authors
- **Read on:** 2026-12-13. **What was read:** the 2021 working paper: introduction, method, Tables 1 to 3. The published version covers 1986–2020 and was read only as an abstract
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125), as the case against the credit sleeve
- **One-line claim:** from 1997 to 2020 more than nine tenths of what US investment-grade bonds earned over bills was the return of Treasuries with the same duration.
- **Decision it changes:** never quote LQD's record as proof that credit risk is paid.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 4 |

_Rationale:_ a clean split of each bond's return, tables by rating; one period, and a kind one for bonds.

## Core focus & narrative
Yields fell for forty years. Anything long went up for that reason alone. The authors replace each corporate bond by
Treasury strips with the same cash flows and ask what is left. For good ratings: very little.

## Methodology & assumptions
- **Data / sample:** dealer quotes for US corporate bonds by rating, July 1997 to June 2020, 276 months.
- **Method:** return = duration-matched Treasury return + the rest. The rest is the pay for credit and liquidity.
- **Key assumption:** realised returns of one falling-yield period are read as they came, not as a forecast.

## Key math

$$r_{i,t} = \underbrace{r^{\mathrm{Tsy}}_{i,t}}_{\mathrm{same\ cash\ flows}} + \underbrace{\left( r_{i,t} - r^{\mathrm{Tsy}}_{i,t} \right)}_{\mathrm{credit\ and\ liquidity}}$$

where $r^{\mathrm{Tsy}}_{i,t}$ is the return of Treasury strips that pay what bond $i$ promised. Economically: first take out
what any safe bond of that length earned; what remains is what you were paid for lending to a company.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Did holders earn a credit premium or a bond rally? | Both show up as "excess return" |
| Observable proxy | Bond by bond, matched strips | Callable bonds shorten when yields fall, so the match is too long (the point of the 2026 century paper, as Wharton's article tells it) |
| Construction | Value-weighted by rating | |
| Test statistic & null | Means; regressions on the stock market | |
| Result | BBB: 4.4% a year over bills, of which 4.0% duration and **0.4%** credit; BB 4.7%, 3.4% and **1.4%**; B 3.4%, 3.0% and 0.4% | Our arithmetic from Tables 1 and 2 (intercept plus beta times the market's mean); it reproduces the table's own totals |
| Interpretation | Little pay for default risk in this period | One period |

## Evidence standard
- **Significance:** with the stock market taken out, no rating has a credit return different from zero ($t$ between −1.70 and −0.56).
- **Sample dates:** yields fell from 1997 to 2020; both parts would look different in 1950–80.

## Economic mechanism
- **Type:** what is left moves with stocks (beta 0.09 for AAA, 0.26 for BBB, 0.39 for BB, 0.50 for B). It is an equity-like risk with, here, no pay of its own.

## What to watch (numbers, not adjectives)
- Share of duration in the average return: AAA 95%, A 92%, BBB 91%, BB 71%.

## Practitioner mindset captured
- Before you call a return a premium, take out what any asset of the same length earned.

## Connection to our platform (required)
- **Credit sleeve (`base_book_v1`)** — *challenges* — LQD's average return in our window is a rates return; the rates sleeve already has it.
- **Weekly swings of our own funds (2008 to March 2025, no average return read)** — *completes the picture* — the **average** came from duration, the **swings** do not: the Treasury fund IEF explains 31% of LQD's weekly moves and 9% of the whole sleeve's, SPY 12% and 35%. In bad weeks the sleeve behaves like stocks (`evidence/sleeve_reads.json`).
- **Failure condition "a dash for cash" (proposal)** — *consistent* — the part that is left after duration is the part that falls with stocks.

## Critique / anti-patterns
- **Regime-narrow** — one falling-yield period. **Publication-bias-tempting** — no: the paper argues against a premium.

## Competing perspectives
- **[ghaderi2025](paper_notes_ghaderi2025.md)** and **[giesecke2011](paper_notes_giesecke2011.md)** — with a century or more of data the premium is there.

## What to do next (learning, not trading)
- [ ] None.
