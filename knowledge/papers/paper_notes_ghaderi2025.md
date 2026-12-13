# Paper Notes: Ghaderi, Plante, Roussanov & Seo (2025) — Pricing of Corporate Bonds: Evidence From a Century-Long Cross-Section

- **Source:** working paper, 29 April 2025, open copy on Wharton's site; a newer version is NBER Working Paper 35578 (2026), *Reconstructing a Century of U.S. Corporate Bonds: Credit Risk in Historical Perspective*
- **Venue / type:** working paper, university authors (Kansas, Wisconsin-Madison, Wharton); no product to sell
- **Read on:** 2026-12-13. **What was read:** the 2025 draft's introduction, return construction and factor tests (sections 4 and 5); of the 2026 version only the abstract and Wharton's article about it
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** the whole US corporate bond market, simply held, earned 4.5% a year over bills from 1926 to 2022 with a Sharpe ratio of 0.58, and credit risk is clearly paid only in samples much longer than the last decades.
- **Decision it changes:** this is the second full study behind the credit sleeve, from authors and data separate from the first.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 3 |

_Rationale:_ hand-collected prices with cross-checks; still a draft, and one filter flatters the average (below).

## Core focus & narrative
Most bond studies start in 2002 because the data do. The authors typed in eighty thousand pages of old price lists and ask
whether "credit risk is not paid", a common finding, is a fact or a short sample. They say: a short sample.

## Methodology & assumptions
- **Data / sample:** monthly quotes from three print sources joined to modern databases, 1895 to 2022, nearly 110,000 bonds; returns from July 1926 to June 2022.
- **Method:** price change plus coupon over the one-month bill, weighted by amount outstanding; then sorts and factor tests in three windows (2004–2016, 1947–2022, 1926–2022).
- **Key assumption:** quotes were prices one could trade at.
- **Filter to remember:** prices below 5 dollars are dropped, and the authors say these are mostly defaulted bonds. The last part of some default losses is therefore missing, so 4.5% is an upper figure.

## Key math

$$rx_{t+1} = \sum_i w_{i,t} \left( \frac{P_{i,t+1} + A_{i,t+1} + C_{i,t+1}}{P_{i,t} + A_{i,t}} - 1 - r_{f,t} \right)$$

where $P$ is the quoted price, $A$ the interest accrued since the last coupon, $C$ a coupon paid in the month, $w$ the
bond's share of the amount outstanding and $r_f$ the bill. Economically: what the owner of the whole market made over cash.
It contains **both** the pay for duration and the pay for credit.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is corporate bond risk paid? | Recent tests say hardly |
| Observable proxy | Returns over bills | Duration is inside |
| Construction | Value weights, one year or more to maturity | Defaulted bonds fall out |
| Test statistic & null | Mean; price of factor risk | Power grows with years |
| Result | 0.37% a month, 4.49% a year, volatility 7.79%, Sharpe 0.58 (1926-07 to 2022-06). The credit-risk factor is not priced in 2004–2016 and is in 1947–2022 ($t$ 4.19) | |
| Interpretation | The premium is real, the short samples were blind | The 2026 version splits off the duration part: still sizable, growing with risk, but not significant for investment grade in the last fifty years |

## Evidence standard
- **In-sample vs OOS:** the years before 1986 are new to the modern literature on credit returns.
- **Independence:** authors, house and data separate from [asvanunt2017](paper_notes_asvanunt2017.md) (AQR and New York University).
- **Significance:** 96 years at a Sharpe ratio of 0.58 is a $t$ of about 5.7 (our arithmetic).

## Economic mechanism
- **Type:** risk premium. Spreads jumped above 8% in the 1930s and to 6% in 2008: the losses come with the recession, when the holder can least bear them.

## Implementation reality
- **Costs / turnover:** none charged. A fund such as LQD holds nearly the same thing for little.

## What to watch (numbers, not adjectives)
- Compare any credit figure with its window: 1926–2022 pays, 1997–2020 hardly (next paper).

## Practitioner mindset captured
- "No premium" in twenty years of data is mostly a statement about the twenty years.

## Connection to our platform (required)
- **Credit sleeve (`base_book_v1`: LQD, HYG)** — *validates* — the same position: held, with its duration.
- **Our window (2007 to early 2025)** — *challenges* — it lies in the part where investment-grade credit paid too little to be seen. Our data can neither confirm nor refute this sleeve.
- **Gate arithmetic** — *consistent* — another premium that needs a century to show; the reason the book is judged as a whole.

## Critique / anti-patterns
- **Data-driven** — the first use of a new database often has errors that later versions fix. **Cost-blind** — yes.

## Competing perspectives
- **[binsbergen_schwert2021](paper_notes_binsbergen_schwert2021.md)** — since 1997 nearly all of the return was duration.

## What to do next (learning, not trading)
- [ ] Read the 2026 version's table of premiums by rating when a copy can be read, and put the duration-free figure here.
