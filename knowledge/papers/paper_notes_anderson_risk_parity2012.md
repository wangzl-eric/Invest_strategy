# Paper Notes: Anderson, Bianchi & Goldberg (2012) — Will My Risk Parity Strategy Outperform?

- **Source:** *Financial Analysts Journal* 68(6), 75–93; read as a Berkeley working paper (2012-01)
- **Venue / type:** journal article, university authors
- **Read on:** 2026-12-13. **What was read:** the working paper in full
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** without borrowing, risk parity kept a Sharpe ratio of 0.50 after trading costs from 1926 to 2010; borrowed up to the market's risk, real financing and trading costs left 0.25 against 0.40 for 60/40.
- **Decision it changes:** run the book without leverage, and when we show it "at 10% volatility", say that this version would have to pay for borrowing.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 5 |

_Rationale:_ same data as the paper above, independent team, every cost shown step by step.

## Core focus & narrative
Risk parity was sold on a back-test with free borrowing. The authors repeat it, add what borrowing and trading cost,
and cut the century into pieces to see when the rule wins.

## Methodology & assumptions
- **Data / sample:** US stocks and Treasuries, 1926–2010; four sub-periods.
- **Method:** inverse volatility; levered monthly to the market's volatility, first with bills, then with the Eurodollar rate, then with trading costs.
- **Key assumptions:** before 1971 borrowing cost 0.6 points over bills (the Eurodollar rate was 1.0 point over bills on average after 1971); trading cost 1% of turnover to 1955, 0.5% to 1970, 0.1% since.

## Key math

$$R^{\mathrm{levered}}_t = \lambda_t R^{u}_t - (\lambda_t - 1) b_t - c_t$$

where $R^{u}$ is the unlevered return, $\lambda_t$ the leverage, $b_t$ the borrowing rate and $c_t$ the trading cost.
Economically: each borrowed dollar earns the asset's return and pays the lender. The spread between the lender's rate
and the bill rate comes straight out of the premium.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Does the Sharpe advantage survive real life? | Costs scale with leverage |
| Observable proxy | Eurodollar rate, turnover times spread | Early costs are assumed |
| Construction | Add one friction at a time | Shows which one hurts |
| Test statistic & null | Return gap to 60/40 | |
| Result | Levered: 0.42 with free borrowing, 0.31 with the Eurodollar rate, **0.25** with trading costs; 60/40 0.40. Unlevered: 0.52, after costs **0.50** | Gap −0.51% a year, $p$ 0.67 |
| Interpretation | Nothing proven either way for the levered form | Sample dates decide |

## Evidence standard
- **In-sample vs OOS:** 1946–1982, 37 years of mostly rising yields: worse than 60/40 and the market even before costs.
- **Significance / trials:** 85 years are not enough to tell the levered version from 60/40.

## Economic mechanism
- **Type:** the same leverage aversion, seen from the lender's side.

## What to watch (numbers, not adjectives)
- The yield regime: the rule's bad era is 1946–1982. If yields rise for decades, so will its troubles.

## Practitioner mindset captured
- Add frictions one by one, and print the number after each.

## Connection to our platform (required)
- **Base book at a 2.1% volatility target** — *validates* — the version we would run is the unlevered one: 0.50 after costs in this paper.
- **Our 10% volatility scale in reports** — *challenges* — from a 2.1% target that is a multiplier of about 4.8. The core is 30% to 71% invested, so the scaled version holds about 1.4 to 3.4 times its capital and borrows. The table must say that this is a comparison scale and that financing is not charged.
- **Rate-shock failure condition (proposal section 2)** — *validates* — 1946–1982 is that condition lasting 37 years.
- **Rule A (the 60/40 as the line)** — *consistent* — over 85 years the gap was −0.51% a year with $p$ 0.67. A 20-year review cannot settle it, so the rule asks for "no shortfall beyond noise" and for what the book adds in bad months.

## Critique / anti-patterns
- **Few** — two assets only; breadth is what a real book adds.

## Competing perspectives
- **[asness_risk_parity2012](paper_notes_asness_risk_parity2012.md)** — the case for.

## How to validate or challenge
Charge our book at 10% volatility with bills plus a spread for the borrowed part and print it beside the free version.

## What to do next (learning, not trading)
- [ ] Add one line on financing under every chart that shows the book scaled to 10% volatility.
