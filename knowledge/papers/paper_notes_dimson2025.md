# Paper Notes: Dimson, Marsh & Staunton (2025) — UBS Global Investment Returns Yearbook 2025 (summary edition)

- **Source:** UBS Investment Bank and London Business School, *Global Investment Returns Yearbook 2025, Public summary edition*
- **Venue / type:** industry yearbook by academics (Cambridge, LBS), yearly since 2000
- **Read on:** 2026-12-13. **What was read:** the public summary edition in full, and the publisher's press release for the world index figures; the full yearbook and its data are paid and were not read
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** since 1900 equities have paid far more than bonds, and bonds a little more than bills; gold hedges inflation but paid little; a broad basket of commodity futures paid a usable premium.
- **Decision it changes:** treat gold and a commodity-futures basket as two different assets with two different evidence files.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 3 |

_Rationale:_ the standard long-run source, built independently of Jordà et al.; the free edition gives averages without standard errors.

## Core focus & narrative
A yearly update of one database. This edition uses 125 years to ask what investors were paid, how often that failed
for decades, and what protects against inflation.

## Methodology & assumptions
- **Data / sample:** 35 markets, 23 of them from 1900 to 2024; equities, bonds, bills, inflation, currencies. UK index-linked gilts 1981–2024; spot gold 1972–2024; an equal-weight commodity-futures index from Bhardwaj, Janardanan & Rouwenhorst.
- **Method:** annualised (geometric) real returns, correlations of real returns with inflation.
- **Key assumptions:** the early index histories are free of survivor bias; the free edition does not show how that was checked.
- **Alternative not taken:** standard errors are not shown in the summary.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | What have risky assets paid over cash and inflation? | Short samples mislead |
| Observable proxy | Total-return indices by country | Quality falls before 1920 |
| Construction | Annualised real returns, world index in dollars | Dollar view |
| Test statistic & null | None shown | Read as estimates only |
| Result | World real return (press release): equities 5.2%, bonds 1.7%, bills 0.5%. US nominal: equities 9.7%, bonds 4.6%, bills 3.4%, inflation 2.9% | Average real bond return over 21 markets only 0.9% |
| Interpretation | Equity premium large, term premium small | The bond figure depends on the century's inflations |

## Evidence standard
- **In-sample vs OOS:** 23 full histories; a second source next to Jordà et al. with different data work.
- **Robustness done / missing:** by country and by decade; no test statistics in the free edition.

## Economic mechanism
- **Type:** risk premium (equity, term). Gold: an inflation and crisis asset with a low return of its own, so it is insurance, not a premium.

## What to watch (numbers, not adjectives)
- Standard deviation of real returns, average over markets: equities 23.0%, bonds 13.2%.
- Stock–bond correlation averages 0.33 across markets (US 0.19) and has been positive again since 2022.
- Since 2000: world equities 3.5% real and 4.3% over bills.
- Correlation with inflation: gold 0.34 (since 1972), an equal-weight commodity-futures portfolio 0.21.

## Practitioner mindset captured
- A premium can be negative for decades; plan the position so that you are still there afterwards.
- Ask an inflation hedge what it costs. Gold's correlation is the highest and its return is the weak part.

## Connection to our platform (required)
- **Equity and rates sleeves (`base_book_v1`)** — *validates* — second independent panel for both premia.
- **Equal risk per sleeve** — *challenges* — the book leans on bonds offsetting equities. The century average of the stock–bond correlation is positive, and our `stock_bond_corr_positive` proxy marks exactly that state.
- **Commodity sleeve** — *challenges* — the good word is for an equal-weight basket of futures. About a third of our sleeve is physical gold and silver (GLD, SLV), which the yearbook calls volatile with a low long-run return.
- **Inflation sleeve (TIP)** — *gap* — the only linkers with history here are UK gilts from 1981; no premium is claimed for them.

## Critique / anti-patterns
- **Missing uncertainty** — averages without standard errors invite over-reading the 1.2-point gap between bonds and bills.

## Competing perspectives
- **[jorda2019](paper_notes_jorda2019.md)** — higher real bond returns (2.5% arithmetic); different countries, maturities and averaging.
- **[anarkulova2022](paper_notes_anarkulova2022.md)** — stresses the loss tail rather than the mean.

## How to validate or challenge
Our own 60/40 since 2005 sits in the "since 2000" window above; compare the excess returns, not the Sharpe ratio alone.

## What to do next (learning, not trading)
- [ ] The full yearbook has per-country tables with standard errors; ask for it only if a decision turns on them.
