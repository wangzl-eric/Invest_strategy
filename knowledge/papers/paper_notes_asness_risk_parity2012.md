# Paper Notes: Asness, Frazzini & Pedersen (2012) — Leverage Aversion and Risk Parity

- **Source:** *Financial Analysts Journal* 68(1), 47–59
- **Venue / type:** journal article, authors at an asset manager (AQR) that sells risk-parity funds
- **Read on:** 2026-12-13. **What was read:** the full article in an open copy
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** weighting assets by one over volatility gave a better Sharpe ratio than the market portfolio or 60/40 from 1926 to 2010, because most investors will not borrow and therefore overpay for risky assets.
- **Decision it changes:** equal risk is a way to combine premia. It is not a premium, and it cannot carry the evidence tier of the book by itself.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ a clear theory and the longest sample; no trading or borrowing costs, and a house interest.

## Core focus & narrative
A 60/40 fund has about nine tenths of its risk in stocks. The authors ask why anyone should be paid for moving risk
from stocks to bonds, and answer with leverage aversion: those who want high returns and may not borrow buy stocks,
so bonds offer more return per unit of risk.

## Methodology & assumptions
- **Data / sample:** US stocks and bonds 1926–2010; with credit and commodities 1973–2010; eleven countries 1986–2010.
- **Method:** weight = one over the volatility of the last three years, monthly; a second version is scaled by one constant so that its volatility equals the market's.
- **Key assumptions:** borrowing at the bill rate, no trading costs; the scaling constant is known after the fact.

## Key math

$$w_{i,t} = k_t \hat{\sigma}_{i,t}^{-1}, \qquad k_t = \frac{1}{\sum_j \hat{\sigma}_{j,t}^{-1}} \ \text{(unlevered)}$$

where $\hat{\sigma}_{i,t}$ is asset $i$'s estimated volatility and $k_t$ makes the weights add to one. Economically:
every asset gets the same stand-alone risk; correlations are ignored.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is risk per dollar mispriced across assets? | Needs a reason: no borrowing |
| Observable proxy | Sharpe ratios of stocks and bonds | One bond boom can make it |
| Construction | Inverse volatility, levered and not | Leverage costs left out |
| Test statistic & null | Return of risk parity minus market | Start and end dates |
| Result | 1926–2010: stocks 0.35, bonds 0.47, 60/40 0.40, risk parity 0.52 (2.20% a year, $t$ 4.67) | The unlevered return is small |
| Interpretation | Safer assets pay more per unit of risk | Same idea as betting against beta |

## Evidence standard
- **In-sample vs OOS:** the second sample with credit and commodities (1973–2010): stocks 0.38, bonds 0.51, credit 0.46, commodities 0.16, risk parity **0.62**, market-weighted 0.43.
- **Other countries (1986–2010):** better Sharpe ratio than 60/40 in all eleven, by 0.07 (Italy) to 0.49 (Japan); the return gap is significant only in Japan and the US.
- **Missing:** costs; see the next paper.

## Economic mechanism
- **Type:** structural: a limit on borrowing. Paid by investors who reach for return without borrowing.
- **Why it should persist:** rules and fear of margin calls.

## Implementation reality
- **Costs / turnover:** small without leverage, decisive with it.
- **Decay / crowding:** 1982–2010 is the best bond market on record; the future cannot repeat it.

## What to watch (numbers, not adjectives)
- Sharpe 0.52 and 0.62 before costs are the ceiling for our core, not 0.7 to 1.0.

## Practitioner mindset captured
- Compare portfolios at equal risk. Return alone rewards the one with more stocks.

## Connection to our platform (required)
- **Core of the base book (`allocator.py`: `inverse_vol_sleeve`, then equal risk across seven sleeves)** — *validates the form* — inverse volatility inside a sleeve is this rule; across sleeves we add correlations.
- **Volatility target of 2.1%** — *consistent* — the core is 30% to 71% invested (weights-only read), so it does not borrow; the financing critique starts only when the book is scaled to 10% volatility for comparison.
- **Recorded book (`rp_trend_book_v1`, Sharpe 0.52 over 2005–2025)** — *consistent* — right on the long-run figure. Nothing in it needs a better explanation than this paper.
- **Equal vote per sleeve** — *gap* — the theory says equal risk across **assets that each carry a premium**. An inflation sleeve or a gold-heavy commodity sleeve gets a full vote in our book without one.

## Critique / anti-patterns
- **Cost-blind** — yes. **Look-ahead** — the levered version's constant uses the whole sample. **Regime** — falling yields in the second half.

## Competing perspectives
- **[anderson_risk_parity2012](paper_notes_anderson_risk_parity2012.md)** — with real borrowing and trading costs the levered version loses to 60/40.

## How to validate or challenge
Our October 2026 study is the replication on funds: the risk-parity core alone had a Sharpe ratio of 0.37 (2005-03 to 2025-04).

## What to do next (learning, not trading)
- [ ] Use 0.4 to 0.5 as the prior Sharpe ratio of the core after costs (our judgement between 0.37 and 0.50).
