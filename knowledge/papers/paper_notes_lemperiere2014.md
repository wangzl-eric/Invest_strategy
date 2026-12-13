# Paper Notes: Lempérière, Deremble, Seager, Potters & Bouchaud (2014) — Two Centuries of Trend Following

- **Source:** *Journal of Investment Strategies* 3(3), 2014; read as arXiv 1404.3274
- **Venue / type:** practitioner journal, authors at a trend-following fund house (Capital Fund Management)
- **Read on:** 2026-12-13. **What was read:** the full arXiv version
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** one fixed trend rule earned a Sharpe ratio of about 0.8 on futures since 1960 and 0.72 on cash prices since 1800, before costs, and it is not just long markets that rose.
- **Decision it changes:** this is the independent confirmation that lets us call trend a documented mechanism.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ different house, data and rule from AQR; one rule and no tuning; no costs and a house interest.

## Core focus & narrative
If trend following works because people behave as they do, it should work in any century. The authors fix one rule on
modern futures and then run it back to 1800 on spot prices.

## Methodology & assumptions
- **Data / sample:** 27 futures (seven commodities, seven ten-year bonds, seven stock indices, six currencies), starting in 1960 with commodities only, currencies in 1973, bonds and indices in 1982; cash prices since 1800 where they exist.
- **Method:** distance of the price from its five-month average, divided by its volatility; take the sign; size by one over volatility.
- **Key assumption:** spot prices stand in for futures before 1960.
- **Alternative not taken:** costs. They name them and leave them out.

## Key math

$$s_i(t) = \frac{p_i(t) - \langle p_i \rangle_{5}(t)}{\sigma_i(t)}, \qquad \mathrm{position}_i = \frac{\mathrm{sign}\left( s_i(t) \right)}{\sigma_i(t)}$$

where $\langle p_i \rangle_{5}$ is the exponential average of the past price with a five-month memory and $\sigma_i$
the volatility of monthly price changes. Economically: how many normal monthly moves the price stands above its own
recent past.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is trend a stable anomaly or a modern accident? | Crowding should have killed it |
| Observable proxy | Price against its average | One parameter: five months |
| Construction | 27 futures, equal risk | Long bias must be removed |
| Test statistic & null | $t$ of the profit, with and without the long bias | Correlated markets |
| Result | Since 1960: Sharpe 0.8, $t$ 5.9, and 5.0 without the long bias. Since 1800: 0.72, $t$ 10.5 and 9.8 | Holds in every group |
| Interpretation | Behaviour, slowly corrected | Flat since 2011 |

## Evidence standard
- **In-sample vs OOS:** 1800–1960 is out of sample to their own rule and to the 2012 paper.
- **By group from each group's start ($t$, then $t$ without long bias):** commodities 0.80 (5.9, 5.0); currencies 0.57 (3.6, 3.4); bonds 0.49 (2.8, **1.6**); indices 0.41 (2.3, 2.1). After 2000, all: 0.75 (2.8, 1.9).
- **Missing:** costs.

## Economic mechanism
- **Type:** mispricing. Traders who follow (surveys show people extend the last move) against traders with a view of value, who step in only when prices are far off: the signal stops growing when it is strong.

## Implementation reality
- **Costs / turnover:** a five-month rule turns over slowly; with costs the recent figure would be lower than 0.75.
- **Decay / crowding:** short-horizon trends have faded. The authors see no decay in the long ones, though their own profit line is flat from 2011 to the end of the paper.

## What to watch (numbers, not adjectives)
- The trend profit and the long-only profit are only 0.15 correlated, so the long bias explains little overall.
- Bonds lose most when it is taken out (2.8 to 1.6): part of the bond trend is the fall in yields since 1982.

## Practitioner mindset captured
- Remove the long bias and quote the second $t$. It answers the question a holder would ask.

## Connection to our platform (required)
- **Trend sleeve (`base_book_v1`)** — *validates* — the independent second study of the same position (long and short, sized by volatility).
- **Our three failed screens** — *consistent in part* — our test is their "without long bias" idea, harder: ours compares with equal risk held long, on 18 funds over 20 years. A true $t$ of 5 over 50 years on 27 futures shrinks to about 3 over 20 years (our arithmetic), and fewer, more alike markets can take it below 2.
- **`trend_saturation_track_a_idea040` (FAIL)** — *challenges* — their saturation is a fact about the average; on our funds it gave no gain (−0.003).

## Critique / anti-patterns
- **Cost-blind** — yes. **House interest** — yes.

## Competing perspectives
- **[huang2020](paper_notes_huang2020.md)** — same question on the 2012 data, more sceptical answer.

## How to validate or challenge
Split our trend sleeve's return into always-long at equal risk and the rest; the second part is the claim.

## What to do next (learning, not trading)
- [ ] None beyond the base book's prior.
