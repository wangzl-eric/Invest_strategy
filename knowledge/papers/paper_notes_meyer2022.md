# Paper Notes: Meyer, Reinhart & Trebesch (2022) — Sovereign Bonds Since Waterloo

- **Source:** *Quarterly Journal of Economics* 137(3), 1615–1680; read as DIW Berlin Discussion Paper 1993
- **Venue / type:** journal article, university and research-institute authors
- **Read on:** 2026-12-13. **What was read:** the discussion paper's introduction, literature review, haircut method and return tables (Tables 3 and 7)
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** foreign-currency government bonds of risky countries paid about 4 points a year more than British or US government bonds over two centuries, after every default.
- **Decision it changes:** an emerging-market dollar-bond fund is a paid risk, not a trap, if it is held through the defaults.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 4 | 4 |

_Rationale:_ bond-by-bond prices with the losses in; two decades of bank-loan lending are left out.

## Core focus & narrative
Sovereign lending looks foolish in the stories about defaults. The authors price every foreign-currency bond traded in
London and New York since 1815, carry holders through more than 300 restructurings and ask whether the coupons paid
for the losses.

## Methodology & assumptions
- **Data / sample:** 266,000 monthly prices of 1,552 bonds, up to 91 countries, 1815–2016. 1974–1994 is missing, because emerging countries then borrowed from banks.
- **Method:** total return per bond including haircuts, one world portfolio weighted by amount issued, excess over UK or US government bonds. Equal weights, shown in an appendix, give a slightly higher real return (7.27%).
- **Alternative not taken:** bank loans, where the 1980s losses fell.

## Key math

$$H = 1 - \frac{\mathrm{PV}(\text{new debt})}{\mathrm{PV}(\text{old debt})}$$

with both present values at the yield after the exchange. Economically: the share of the claim a holder lost by taking
the new bond instead of being paid on the old one. The average is 44%, so default is expensive but rarely total.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Do coupons pay for sovereign default? | Stories remember only the defaults |
| Observable proxy | Traded prices in London and New York | Loans are not traded, so not in |
| Construction | Monthly total returns with losses booked | Haircut needs an exit yield |
| Test statistic & null | Mean, sd, Sharpe by era | Eras chosen by history, not by result |
| Result | Real 6.85% a year (geometric 5.78, sd 15.03); 4.29 points over safe governments, Sharpe 0.32 | Positive in all five eras |
| Interpretation | Paid like equities | The authors find it hard to square with credit-risk models |

## Evidence standard
- **In-sample vs OOS:** excess and Sharpe by era: 1815–69 2.96 (0.23); 1870–1914 3.70 (0.48); 1915–45 2.33 (0.16); 1946–73 8.07 (0.52); 1995–2016 6.26 (0.33).
- **Missing:** the years 1974–1994, which is where the contrary study finds its losses.

## Economic mechanism
- **Type:** risk premium: defaults come in world crises, together with equity losses. Paid by governments that need foreign currency.

## Implementation reality
- **Costs / turnover:** none in the numbers. EMB holds the modern index for a fund fee.

## What to watch (numbers, not adjectives)
- Over bills: 4.75% (0.35); 1995–2016: 9.52% (0.66), the years a modern fund is judged on and not the normal rate.
- US top-rated corporates since 1900 in the same table: −1.59% over bills, a warning about duration in credit numbers.

## Practitioner mindset captured
- Count the losses bond by bond, then look at the portfolio. The average survives what the stories do not.

## Connection to our platform (required)
- **Credit sleeve, EMB (`base_book_v1`)** — *validates* — long, held, dollar-denominated; same payer.
- **Our window** — *challenges* — 2007 to early 2025 sits mostly inside the best modern era, so EMB's record with us flatters the premium.
- **IDEA-090** — *gap* — our lake has no emerging-market bond return before 2007, so the crisis behaviour of this premium before that comes from papers only.

## Critique / anti-patterns
- **In-sample storytelling** — low. **Coverage** — the missing two decades are the bad ones for lenders.

## Competing perspectives
- **[klingen2004](paper_notes_klingen2004.md)** — 1970–2000 including bank loans: premium about zero.
- **[borri_verdelhan2011](paper_notes_borri_verdelhan2011.md)** — modern index, 1995–2011: pay rises with exposure to US credit risk.
- Lindert & Morton (1989), cited in the paper, find 0.4 points for 1850–1983.

## How to validate or challenge
Link the two halves: this paper's bonds outside 1974–1994 and the loan returns inside it. The blend is our honest prior.

## What to do next (learning, not trading)
- [ ] Use about 2 points a year as the prior premium for EMB, not the 6 points of 1995–2016 (our judgement).
