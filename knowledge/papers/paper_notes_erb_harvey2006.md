# Paper Notes: Erb & Harvey (2006) — The Strategic and Tactical Value of Commodity Futures

- **Source:** *Financial Analysts Journal* 62(2), 69–97; open copy at Duke University
- **Venue / type:** journal article (TCW and Duke)
- **Read on:** 2026-12-13. **What was read:** the article up to Table 5 (returns, diversification return, roll)
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125), as the case against the commodity sleeve
- **One-line claim:** the average single commodity future earned about nothing over bills; what a basket earned came from rebalancing many assets that do not move together.
- **Decision it changes:** never assume that one commodity fund, least of all gold or silver, carries "the commodity premium".

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 4 |

_Rationale:_ published in the same issue as the opposite claim, on largely the same data, with the arithmetic shown.

## Core focus & narrative
If commodity futures pay a premium, the parts should pay it too. The authors look at the parts and find gains and losses
in equal number. The equal-weight basket still earns, because buying what fell and selling what rose each month turns
volatility into growth when the parts are unrelated.

## Methodology & assumptions
- **Data / sample:** 36 futures 1959–2004; twelve GSCI members from December 1982 to May 2004 in detail.
- **Method:** geometric excess returns, share explained by the roll, the "diversification return".
- **Key assumption:** monthly rebalancing at no cost.

## Key math

$$\mathrm{DR} = G_{\mathrm{portfolio}} - \sum_i w_i G_i \approx \frac{1}{2} \left( 1 - \frac{1}{K} \right) \bar{\sigma}^2 (1 - \bar{\rho})$$

where $G$ are compound returns, $w_i = 1/K$ the weights of $K$ assets, $\bar{\sigma}^2$ their average variance and
$\bar{\rho}$ their average correlation. Economically: the gain from rebalancing. With volatility 30% and no correlation
it is about 4% a year at $K = 12$, and it needs no premium in any part.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is there a premium in single commodities? | A basket can hide the answer |
| Observable proxy | Compound excess return per future | Compounding punishes volatile assets |
| Construction | Equal weights, rebalanced and not | The gap between the two is the point |
| Test statistic & null | Mean and $t$ per future | Average absolute $t$ of 0.8 |
| Result | Average of 36: −0.51% a year, 18 above zero and 18 below, one (corn) significant; the same 36 rebalanced to equal weights: 4.5%, clearly above zero | The parts and the basket disagree |
| Interpretation | Strategy return, not asset premium | Gorton & Rouwenhorst read the same basket as a premium |

## Evidence standard
- **1982-12 to 2004-05, compound excess a year (Sharpe):** GSCI 4.49% (0.26), equal-weight twelve 1.01% (0.10), copper 6.17% (0.24), agriculture −3.13%, **gold −5.68% (−0.40), silver −8.09% (−0.32)**.
- **Later check:** Main, Irwin, Sanders & Smith (*Journal of Commodity Markets* 10, 2018, 22–28; abstract only) find the average single-future premium about zero before and after the index-fund wave.

## Economic mechanism
- **Type:** structural. The rebalancer is paid for supplying liquidity against the moves, and only while prices do not trend and correlations stay low.

## What to watch (numbers, not adjectives)
- The roll explains most of the difference **between** commodities over long periods. That is a ranking fact, not a reason to own all of them.
- The GSCI's history is an energy history; weights change the sign of the answer.

## Practitioner mindset captured
- Ask of any basket: do the parts earn it, or does the rebalancing?

## Connection to our platform (required)
- **Commodity sleeve (`base_book_v1`)** — *challenges* — gold and silver, about a third of the sleeve, are the two worst entries in the table. GSG, the GSCI fund, had a good sample here that ended in 2004, before its fund started.
- **Inverse-volatility weights, monthly** — *consistent* — the sleeve does rebalance, so it earns part of this gain, on six funds of which GSG already holds oil and farm goods again.
- **`commodity_carry_xs_idea053` (FAIL, five funds)** — *consistent* — ranking by the roll needs many markets; we had five.

## Critique / anti-patterns
- **Regime-narrow evidence** — 1982–2004 was a long fall in gold and silver; after 2004 both rose strongly. The finding is "no reliable premium", not "always negative".

## Competing perspectives
- **[gorton2006](paper_notes_gorton2006.md)**, **[janardanan2026](paper_notes_janardanan2026.md)** — the basket is the asset, and 155 years of it paid.
- **[barro_misra2016](paper_notes_barro_misra2016.md)** — a separate route to the same view on gold.

## How to validate or challenge
With the futures chains: average single-root excess return against the rebalanced basket, 2010 to now.

## What to do next (learning, not trading)
- [ ] Use this note whenever a card says "commodities carry a premium" without naming the basket.
