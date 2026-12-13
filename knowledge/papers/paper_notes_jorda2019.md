# Paper Notes: Jordà, Knoll, Kuvshinov, Schularick & Taylor (2019) — The Rate of Return on Everything, 1870–2015

- **Source:** *Quarterly Journal of Economics* 134(3), 1225–1298; open version: Federal Reserve Bank of San Francisco Working Paper 2017-25
- **Venue / type:** journal article, university and central-bank authors (no product to sell)
- **Read on:** 2026-12-13. **What was read:** the working paper of December 2017 (data section and return tables); the published text was not compared line by line
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** over 146 years in 16 rich countries, equities paid about 5.9 points a year over bills and long government bonds about 1.5 points; both premia are real, and the bond one is small.
- **Decision it changes:** hold both, but expect a bond premium that twenty years of data can neither confirm nor reject.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 4 |

_Rationale:_ the widest country panel with consistent total returns; annual data and no costs, so it tells us what to expect, not how to trade.

## Core focus & narrative
Studies of one lucky market (the US) overstate premia. The authors rebuild yearly total returns on bills, long
government bonds, equities and housing in 16 countries from 1870 and ask what each paid, how risky it was, and
whether that held before and after the second world war.

## Methodology & assumptions
- **Data / sample:** 16 countries, 1870–2015, 1,739 country-years for the matched panel, annual. Bonds target about ten years of maturity; before the war some are perpetuals.
- **Method:** equal weights across countries, arithmetic and geometric means, excess returns over bills.
- **Key assumptions:** total returns are measured well in war and hyperinflation years; a country-year is one observation although countries move together.
- **Alternative not taken:** weighting by GDP is shown beside and moves equity from 6.6% to 7.0%.

## Key math

$$R_t = \frac{P_t - P_{t-1}}{P_{t-1}} + Y_t, \qquad R^{e}_t = R_t - R^{\mathrm{bill}}_t$$

where $P_t$ is the year-end price, $Y_t$ the year's dividend or coupon over the starting price, and
$R^{\mathrm{bill}}_t$ the bill return. Economically: what the holder was paid for not sitting in cash.

How long a premium takes to show: $t \approx \mathrm{SR} \times \sqrt{T}$, so a Sharpe ratio (SR) of 0.28 needs
$(2/0.28)^2 \approx 51$ years for $t = 2$, and 0.18 needs about 123 years (our arithmetic, not the paper's).

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Do risky assets pay more than safe ones everywhere, or only in the US? | One surviving market would mislead |
| Observable proxy | Annual total returns by asset and country | Pre-war bond maturities differ |
| Construction | Equal-weight panel, excess over bills | Countries are correlated, so the panel is worth far fewer than 1,739 draws |
| Test statistic & null | Means and dispersion; no formal test | The reader must do the test |
| Result | Excess over bills: equities 5.91% (sd 21.43, geometric 3.81); bonds 1.53% (sd 8.38, geometric 1.19). After 1950: 7.41% and 1.91% | Both positive in both halves |
| Interpretation | Equity and term premia exist in the long run | It says nothing about the next twenty years |

## Evidence standard
- **In-sample vs OOS:** for the equity premium (named on US data, Mehra & Prescott 1985) fifteen other countries are new data. For the term premium likewise.
- **Significance / trials:** no test in the text. Sharpe ratios from the table: equities 0.28, bonds 0.18 (after 1950: 0.31 and 0.21). One average country over 146 years gives $t$ about 3.3 and 2.2.
- **Robustness done / missing:** weighted and unweighted, pre- and post-1950, 1980; costs and taxes are missing.

## Economic mechanism
- **Type:** risk premium. Equity holders are paid by everyone who will not bear recessions; long-bond holders by borrowers and cash holders who will not bear inflation and rate risk.
- **Why it should persist:** the bad states are real and cannot be diversified away.
- **Limits to arbitrage:** none needed; it is pay for risk, not a mistake.

## Implementation reality
- **Costs / turnover:** buy and hold, so near zero; index funds did not exist for most of the sample.
- **Decay / crowding:** real safe returns fall for long stretches (bills and bonds together lost 0.8% a year in 1950–80).

## What to watch (numbers, not adjectives)
- **Spread across countries:** real equity return 3.25% (France) to 9.98% (Finland), US 8.39%; real bonds 1.41% (Spain) to 3.58% (Denmark), US 2.79%.
- **Conditions where it weakens or flips:** bonds after inflation shocks and under financial repression.

## Practitioner mindset captured
- The US is the upper part of the range. Size a premium by the panel, not by the country you know.
- A premium that needs a century to show cannot be judged on one backtest. The book must be built on the prior and checked for harm.

## Connection to our platform (required)
- **Base book, equity sleeve (`base_book_v1`: SPY, IWM, EFA, EEM, EWJ)** — *validates* — same position (long, held) and the same payer; documented outside the US.
- **Base book, rates sleeve (SHY, IEF, TLT)** — *validates, weakly* — the premium is there but small (SR about 0.2). Our window (2004 to early 2025) holds the end of the long fall in yields and the losses of 2022, so its bond return says little about the next twenty years.
- **Recorded screens** — *consistent* — always holding duration gave our carry screen most of its score (IC 0.180 of 0.223, `duration_carry_ts_idea049`). That is this premium, not timing skill.
- **Gate arithmetic** — *gap* — the pool's Sharpe gates read 20 years; at these Sharpe ratios single sleeves cannot pass them. The case for the book is the combination.

## Critique / anti-patterns
- **Regime-narrow evidence** — avoided by design. **Cost-blind** — yes. **Survivorship** — reduced, but all 16 countries are rich today.

## Competing perspectives
- **[anarkulova2022](paper_notes_anarkulova2022.md)** — with 39 markets and 1841–2019, thirty-year equity holders lost to inflation far more often than US data suggest.
- **[dimson2025](paper_notes_dimson2025.md)** — an independent panel with the same two signs and a smaller real bond return.

## How to validate or challenge
Compare SPY, EFA and IEF excess returns over our sample with the ranges above; the test has no power to reject, only to flag an error in our data.

## What to do next (learning, not trading)
- [ ] Use 0.2 to 0.3 as the prior Sharpe of a single asset-class premium wherever a card cites one.
