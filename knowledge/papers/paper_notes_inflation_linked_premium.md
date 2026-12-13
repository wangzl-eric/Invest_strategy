# Topic Note: Is there a documented premium in inflation-linked bonds? (five papers)

- **Sources and what was read (2026-12-13):**
  1. Pflueger, C. & Viceira, L. (2011). *An Empirical Decomposition of Risk and Liquidity in Nominal and Inflation-Indexed Government Bonds.* Harvard Business School working paper, May 2011. Abstract, introduction, Table I.
  2. Andreasen, M., Christensen, J. & Riddell, S. (2020). *The TIPS Liquidity Premium.* Federal Reserve Bank of San Francisco WP 2017-11, July 2020. Abstract and key figures.
  3. D'Amico, S., Kim, D. & Wei, M. (2010). *Tips from TIPS.* Federal Reserve Board FEDS 2010-19. Abstract and key figures.
  4. Kothari, S. P. & Shanken, J. (2004). *Asset Allocation with Inflation-Protected Bonds.* Financial Analysts Journal 60(1), 54–70. March 2002 draft, Tables 3 to 6.
  5. Swinkels, L. (2018). *Simulating historical inflation-linked bond returns.* Journal of Empirical Finance 48, 374–389. Abstract only.
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** linkers pay a real-rate premium plus something for poor trading, but the realised evidence is two short samples and the longer ones are simulated. It is not a documented premium of its own.
- **Decision it changes:** hold TIP as a kind of Treasury, not as a separate paid risk with a vote equal to equities.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ careful authors; the market itself is young (US 1997, UK 1981), so no author can give a long record.

## Core focus & narrative
An inflation-linked bond removes inflation risk from a government bond. Theory says its holder should therefore earn
**less** than the holder of a normal bond. In the first US decade the opposite happened. The papers ask why, and answer:
the bonds were hard to sell, so early buyers were paid for that, and real rates fell.

## Methodology & assumptions
- **Data / sample:** US TIPS 1999-04 to 2009-12 and UK linkers 1985-04 to 2009-12 (paper 1); US dealers' prices to 2016 (2); US curve to 2007 (3); hypothetical five-year US linkers for 1953–2000 built from inflation forecasts, and real ones from February 1997 (4); simulated series for 41 countries from 1987 (5).
- **Method:** yield regressions and term-structure models split the yield gap between normal and linked bonds into expected inflation, inflation premium and liquidity.
- **Key assumption:** the liquidity part can be told from the rest by trading measures.

## Key math

$$y^{\mathrm{nominal}} - y^{\mathrm{linked}} = \pi^{e} + \mathrm{IRP} - L$$

where $y$ are yields of the same maturity, $\pi^{e}$ expected inflation, $\mathrm{IRP}$ the premium a normal bond pays
for inflation risk and $L$ the extra yield a linker pays for being hard to trade. Economically: the linker holder gives
up $\mathrm{IRP}$ and is paid $L$.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | What is a linker holder paid for? | Real-rate risk, or a young market's discount |
| Observable proxy | Realised excess returns; yield gaps | Ten good years for all bonds |
| Construction | Regress the gap on trading measures | Liquidity is unobserved |
| Test statistic & null | Mean log excess return | One decade, no power |
| Result | US 10-year: linkers 4.16% (sd 7.67) against 3.26% for normal bonds; **UK 20-year: linkers 1.66% (sd 9.25) against 3.47% (14.67)** | Opposite order in the two countries |
| Interpretation | The US gap was pay for poor trading | It shrank as the market grew |

## Evidence standard
- **In-sample vs OOS:** realised returns come from one pair of authors. The two long series are simulated, so they say what linkers would have done if priced as the model says.
- **Simulated 1953–2000 (paper 4, five-year bonds):** 2.56% a year after inflation (sd 5.88) against 2.73% (7.55) for normal bonds; correlation with stocks −0.05 against 0.24.
- **Realised, the first four US years (paper 4, ten-year bonds, 1997-02 to 2000-12):** −0.55% a year after inflation, against 4.99% for normal Treasuries. The next ten years turned that order round (4.16% against 3.26%, paper 1). Two short windows, two opposite answers.
- **Size of the liquidity part:** 0.4 to 0.7 points in normal times, above 2 points in 2008 (1); 0.34 on average, peak 2.68 (2); about 1 point in the first years and little later (3).

## Economic mechanism
- **Type:** mostly the Treasury term premium in real form (rate risk), plus pay for thin trading that has shrunk. No party clearly pays an "inflation-linked premium"; issuers save the inflation premium instead.

## What to watch (numbers, not adjectives)
- A linker fund falls with real yields: 2013 and 2022 hurt it like a normal bond.
- In a run for cash the discount widens fast (2008: from about 0.5 to over 2 points).

## Practitioner mindset captured
- An insurance policy against inflation should cost something. If it seems to pay, ask which other risk is being paid.

## Connection to our platform (required)
- **Inflation sleeve (`base_book_v1`: TIP alone)** — *challenges* — one fund, one seventh of the risk, on a premium nobody has documented twice on realised returns. **Evidence tier for this sleeve: not met.**
- **Episode review (2026-12-13)** — *consistent* — TIP was the largest loser in 7 of the recorded book's 11 worst stretches while holding 14% to 23% of the money. Low volatility buys it a big weight, and the risk it carries is the rate risk of the next sleeve.
- **Rates sleeve** — *could improve* — TIP inside the rates sleeve would keep the holding and give the term premium one vote instead of two. This is a design question for the lead, to be settled before any run.
- **IDEA-090** — *consistent* — the jump in the liquidity discount is the "stress volatility" that card wants to size on.

## Critique / anti-patterns
- **Regime-narrow evidence** — every realised sample sits in a fall of real yields.
- **In-sample storytelling** — the liquidity label is estimated, not observed.

## Competing perspectives
- **[dimson2025](paper_notes_dimson2025.md)** — uses UK linkers from 1981 as an inflation hedge and claims no premium.

## How to validate or challenge
Regress TIP's excess return on IEF and TLT since 2004: if the intercept is near zero, TIP is a Treasury by another name. It is a descriptive check, to be run only with the lead's agreement, because it looks at a sleeve of an unrun book.

## What to do next (learning, not trading)
- [ ] If a sixth paper with realised returns from a second house turns up, re-judge the tier here.
