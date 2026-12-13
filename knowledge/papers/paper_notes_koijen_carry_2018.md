# Paper Notes: Koijen, Moskowitz, Pedersen & Vrugt (2018) — Carry

- **Source:** *Journal of Financial Economics* 127(2), 197–225, DOI 10.1016/j.jfineco.2017.11.002
- **Venue / type:** journal article, university authors, two of them also at AQR
- **Read on:** 2026-03 (three book studies), re-read against the paper 2026-12-13. **What was read:** the accepted manuscript in full, with its tables
- **Surfaced in:** *Expected Returns* (Ilmanen), *Fixed Income Relative Value Analysis* (Darbyshire), *Global Macro Trading* (Gliner); re-checked for the base book (`base_book_v1`, goal G125)
- **One-line claim:** what an asset pays if its price stands still predicts what it will pay, in every class studied; holding high carry against low carry had a Sharpe ratio of about 0.8 per class and 1.2 for all together, before costs.
- **Decision it changes:** use carry to choose **between** assets. To time one country's duration it adds little over holding.

> **Correction, 2026-12-13.** In the earlier version the DOI, the table of Sharpe ratios (0.4 to 0.7 per class, 0.81 together), the regression coefficients ("about 1.0"), the portfolio rule ("top and bottom third") and the correlations were wrong, and so was the statement that all carry strategies have negative skew. The bond formula left out the duration in front of the roll-down, which turned its worked example from positive into negative carry. Our code never used that snippet: `duration_carry_rolldown` in [rates.py](../../alpha_research/signals/library/rates.py) has the duration in it. The numbers below are from the paper's Tables 2, 4, 6, 7 and 9.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 4 |

_Rationale:_ one definition, nine markets, costs shown; the sample is also the sample the idea grew up on.

## Core focus & narrative
Carry was a word for a currency trade. The authors define it for anything: the return you get if the price does not
move. It is known today, without a model. Then they ask whether it only describes or also predicts.

## Methodology & assumptions
- **Data / sample:** to September 2012, from March 1988 (equity indices), November 1983 (currencies, ten-year bonds), January 1980 (commodities), August 1971 (US Treasuries by maturity), January 1973 (US credit), 1996 to 2011 (index options).
- **Method:** rank assets by carry within a class; weights follow the rank, long the top and short the bottom; each class scaled to the same risk with its own full-sample volatility; monthly.
- **Key assumption:** the scaling between classes uses the whole sample (harmless for the Sharpe ratio per class).
- **Alternative shown:** timing each asset by the sign of its own carry (their Table 6). That is the form our sleeve uses.

## Key math

$$C_t = \frac{S_t - F_t}{F_t}, \qquad r_{t+1} = C_t + E_t\left[ \frac{\Delta S_{t+1}}{F_t} \right] + u_{t+1}$$

where $S_t$ is the spot price, $F_t$ the futures price and $u$ the surprise. Economically: return = what it pays if
nothing moves + the expected price move + luck.

For a bond of maturity $\tau$:

$$C^{\tau}_t \approx \left( y^{\tau}_t - r^{f}_t \right) - D^{\mathrm{mod}} \left( y^{\tau-1}_t - y^{\tau}_t \right)$$

where $y^{\tau}$ is the yield, $r^{f}$ the cash rate and $D^{\mathrm{mod}}$ the modified duration. Economically: the
slope you earn plus the price gain from getting one year shorter on an unchanged curve.
**Example:** ten-year 4.5%, nine-year 4.3%, cash 5.3%, duration 8. Slope −0.8%, roll-down 8 × 0.2% = +1.6%, carry
**+0.8%**. Without the duration one gets −0.6%, the old note's answer, with the wrong sign.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is carry only the visible part of return, or a forecast? | If prices moved against it one for one, carry would pay nothing |
| Observable proxy | Futures curve, yields, dividends | Equity carry needs expected dividends |
| Construction | Rank weights per class | Long–short: needs both sides |
| Test statistic & null | Sharpe ratio; regression of return on carry against 0 and 1 | Standard errors clustered by month |
| Result | See the table | Coefficient 1.28 in equities, 0.64 in Treasuries, **0.01 in commodities** |
| Interpretation | A common premium, not a currency story | Risk explains part of it |

| Class | Carry Sharpe | Holding all, equal weight | Regression on carry ($t$) |
|---|---|---|---|
| Equity indices | 0.91 | 0.33 | 1.28 (3.00) |
| Ten-year bonds, across countries | 0.52 | **0.74** | 1.47 (3.24) |
| 10y–2y slope, across countries | 1.03 | 0.01 | 0.48 (2.94) |
| US Treasuries by maturity | 0.68 | 0.57 | 0.64 (2.14) |
| Commodities | 0.60 | 0.08 | 0.01 (0.13) |
| Currencies | 0.68 | 0.36 | 1.28 (3.23) |
| US credit | 0.47 | 0.34 | 2.07 (2.97) |
| Index calls / puts | 0.37 / 1.80 | −0.23 / −1.01 | −0.05 / 0.77 |
| All together | **1.20** | 0.40 | |

## Evidence standard
- **In-sample vs OOS:** the paper is the discovery study for most classes. Independent later evidence: [baltussen2021](paper_notes_baltussen2021.md) (1800–2016, abstract only) and, for bonds, [baltussen_martens_penninga2021](paper_notes_baltussen_martens_penninga2021.md).
- **Timing instead of ranking (Table 6):** US Treasuries 0.60 by the sign of carry and **0.31** against the carry's own average; holding them is 0.57. Ten-year bonds across countries 0.65 and 0.69.
- **Costs (Table 9):** Treasuries fall from 0.68 to 0.63, 0.57 and 0.39 at one, two and five half-spreads. With a twelve-month average of carry turnover drops from 2.5 to 0.5 and the Sharpe ratio is 0.78 before and 0.71 at the dearest cost. Options do not survive costs.

## Economic mechanism
- **Type:** risk premium in part. Carry loses when liquidity dries up and volatility rises; its three worst stretches are August 1972 to September 1975, March 1980 to June 1982 and August 2008 to February 2009.
- **Not a crash premium in general:** skew is −0.68 for currencies and −0.40 for commodities, but +0.24 for equities, +0.47 for Treasuries and about zero for all together.
- **The exception that concerns us:** Treasury carry has the **opposite** loadings. It tends to gain when liquidity is poor and volatility high.

## Implementation reality
- **Costs / turnover:** fine for futures, see above.
- **Decay / crowding:** the sample ends in 2012.

## What to watch (numbers, not adjectives)
- Correlations between the nine carry strategies are small: 24 of 36 positive, 10 significant.
- In a class where the coefficient is zero (commodities), carry is a label for "which one", not a return you receive.

## Practitioner mindset captured
- Split every expected return into what is visible today and what you must forecast. Then test only the second part.

## Connection to our platform (required)
- **Duration-carry sleeve (`base_book_v1`; `duration_carry_ts_idea049`, PASS then no-go)** — *validates the formula, challenges the use* — our score is this formula per unit of duration. Our rule is the timing form: 0.60 against 0.57 for holding, the same small gap that our adversarial review found (IC 0.223 against 0.180 for always long).
- **`duration_carry_xs_idea049` (FAIL)** — *challenges the paper here* — ranking US maturities earned 0.68 in the paper and a rank IC of −0.064 with us.
- **`commodity_carry_xs_idea053` (FAIL)** — *consistent* — a coefficient of 0.01 says the basis did not predict returns one for one; their 0.60 came from many markets.
- **A cheap change to remember** — *gap* — the twelve-month average of carry cuts turnover by four fifths at no loss. Our sleeve uses the month-end value. It is a design choice and would be a new variant, with its own count.

### From the first readings (three books)

**Connections to FIRV (Darbyshire) chapters**

| Chapter | Connection |
|---------|------------|
| Ch12 — Asset Swaps | ASW spread = carry component of a bond position; Koijen unifies into one carry framework |
| Ch9 — Analytic Process | Carry is the second pillar alongside fitting residuals; high-conviction = positive carry AND cheap residual |
| Ch5 — Yield/Duration/Convexity | Roll-down needs duration-aging; convexity affects roll-down for long-dated bonds |
| Ch20 — Broader Perspective | Global carry factor links FIRV to multi-asset construction (rates + FX + credit) |

**Connections to Global Macro Trading (Gliner) chapters**

| Chapter | Connection |
|---------|------------|
| Ch4 — Building blocks | Carry is the unifying signal across all four asset classes |
| Ch6 — Systematic trading | Multi-asset carry factor is a direct implementation of Gliner's systematic framework |
| Ch7 — FX | Interest-rate differentials = FX carry; most liquid, widely traded |
| Ch10 — Commodities | Roll yield = commodity carry; backwardation signals high expected carry |
| Ch11 — Central banks | Rate policy sets FX carry levels; QE compressed carry by flattening curves |

**Connections to Expected Returns (Ilmanen):** carry is one of Ilmanen's four major
return drivers (carry, value, momentum, liquidity); this paper is the cross-asset
empirical backbone for the "carry" chapter.

## Critique / anti-patterns
- **In-sample storytelling** — little; the definition leaves few choices. **House interest** — two authors at AQR.
- **Regime** — bonds and Treasuries sit in falling yields from 1981 on.

## Competing perspectives
- **[thornton_valente2012](paper_notes_thornton_valente2012.md)** — US forward-rate timing adds nothing after 1970.

## How to validate or challenge
Our two recorded IDEA-049 screens are the replication on US funds: formula right, timing gain small, ranking not confirmed.

## What to do next (learning, not trading)
- [ ] Open question from the books that stays open: carry after 2012, outside the paper's sample.

**Related papers:** Fama (1984); Fama & Bliss (1987); Cochrane & Piazzesi (2005); Lustig, Roussanov & Verdelhan (2011); Brunnermeier, Nagel & Pedersen (2008); Gorton & Rouwenhorst (2006).
