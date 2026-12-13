# Paper Notes: Huang, Li, Wang & Zhou (2020) — Time Series Momentum: Is It There?

- **Source:** *Journal of Financial Economics* 135(3), 774–794, DOI 10.1016/j.jfineco.2019.08.004
- **Venue / type:** journal article, university authors
- **Read on:** 2026-12-13. **What was read:** the full article in an open copy
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125), as the case against the trend sleeve
- **One-line claim:** the famous predictability of the past 12-month return is mostly a statistical illusion; a rule that holds each market by the sign of its long-run average earns nearly as much.
- **Decision it changes:** judge trend against holding, not against zero.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 5 |

_Rationale:_ top journal, the discovery paper's own 55 markets, and the same comparison our screens make.

## Core focus & narrative
The 2012 paper pooled 55 markets and found a $t$ of 4.3. The authors ask whether the pooled test is honest when
markets have different average returns, and whether the trading profit needs any prediction at all.

## Methodology & assumptions
- **Data / sample:** the same 55 futures and forwards, January 1985 to December 2015.
- **Method:** one regression per market; two bootstraps of the pooled $t$; a rival rule that uses the sign of the average return up to now.
- **Key assumption:** the bootstrap under "no predictability" keeps each market's mean.

## Key math

$$r_{i,t+1} = \alpha + \beta r_{i,t-12,t} + \varepsilon_{i,t+1}, \qquad \text{rival rule: } \mathrm{sign}\left( \bar{r}_{i,1 \to t} \right)$$

where $r_{i,t-12,t}$ is market $i$'s past 12-month return and $\bar{r}_{i,1 \to t}$ its average return so far.
Economically: a pooled $\beta$ mixes "this market is rising now" with "this market always rises". The rival rule uses
only the second.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is there prediction, or only different averages? | The two look alike in a pool |
| Observable proxy | Past 12-month return | Same as the 2012 paper |
| Construction | Market by market, then pooled with bootstrap | Few markets have power alone |
| Test statistic & null | $t$ against simulated 5% lines | Pooled 4.34 against 12.53 or 4.83 |
| Result | 47 of 55 markets have $t$ below 1.65. Trend 0.39% a month, rival 0.25%, gap 0.14% ($p$ 0.19) | Sized by volatility: 1.16%, 0.74%, gap 0.42% ($p$ 0.07) |
| Interpretation | Little sign of prediction | The gap is positive, only not proven |

## Evidence standard
- **In-sample vs OOS:** out-of-sample fit is better than the average in three of 55 markets.
- **Robustness:** the **short side earns nothing**: −0.05% a month ($t$ −0.72), or −0.14% ($t$ −1.07) sized by volatility.

## Economic mechanism
- **Type:** if the rival is right, the return is the ordinary pay for holding assets that rise.

## What to watch (numbers, not adjectives)
- The gap between trend and holding: 0.42% a month at the 2012 paper's high volatility, $p$ 0.07. Watch that gap, not the trend return.

## Practitioner mindset captured
- Before crediting a signal, build the dumbest rule that shares its long positions.

## Connection to our platform (required)
- **Our three trend screens (all FAIL)** — *validates our method and result* — the spanning test against equal-weight and inverse-volatility holding is this paper's rival rule. Alphas 0.28%, 2.16% and 2.41% a year with $t$ 0.55, 1.20, 1.26: the same "positive, not proven".
- **Trend sleeve, long and short (`base_book_v1`)** — *challenges* — if shorts earn nothing, they are there for falling markets only. The proposal should say so and not count on a return from them.
- **Trend gate, long or flat (PASS)** — *consistent* — the gate keeps the side that earned something.

## Critique / anti-patterns
- **Low power** — with one market at a time almost nothing is significant, so absence of proof is not proof of absence. The century studies answer part of this with more years.

## Competing perspectives
- **[lemperiere2014](paper_notes_lemperiere2014.md)** — $t$ of 5.0 after removing the long bias, on data from 1960.
- **[hurst2017](paper_notes_hurst2017.md)** — positive in every decade; no comparison with holding.

## How to validate or challenge
Our own recorded spanning tests are the replication on funds.

## What to do next (learning, not trading)
- [ ] In the base book's report, show the trend sleeve beside "always long at the same risk" (design only until the book runs).
