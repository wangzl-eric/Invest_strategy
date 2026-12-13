# Paper Notes: Baltussen, Martens & Penninga (2021) — Predicting Bond Returns: 70 Years of International Evidence

- **Source:** *Financial Analysts Journal* 77(3), 133–155; open access
- **Venue / type:** journal article, authors at Robeco and Erasmus University (the house sells bond timing)
- **Read on:** 2026-12-13. **What was read:** the full article with its tables
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** leaning into long bonds when the curve is steep, when bonds have risen and when stocks and commodities have fallen earned a Sharpe ratio of 0.87 over 1950–2019, with no bond exposure on average.
- **Decision it changes:** this is the one study that supports timing duration by the curve on data nobody had used; it sets our prior for that part at 0.4 to 0.6.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ a real new sample (1950–1981, rising yields) and nine extra countries; a house interest.

## Core focus & narrative
Everything we know about bond timing comes from the years after 1981, when yields fell. The authors collect six
ten-year government bond markets back to 1950, when yields rose for thirty years, and run the known signals unchanged.

## Methodology & assumptions
- **Data / sample:** Australia, Canada, Germany, Japan, UK, US, January 1950 to May 2019, monthly; nine more countries as a check.
- **Method:** each signal as a ten-year z-score, capped at ±1; position proportional to the signal; average over countries.
- **Key assumption:** the early ten-year bonds could be traded and shorted.
- **Alternative not taken:** roll-down. They use the plain yield spread.

## Key math

$$z_{t} = \frac{ S_t - \bar{S}_{t-119 \to t} }{ \mathrm{sd}( S_{t-119 \to t} ) }, \qquad S_t = y^{10y}_t - r_t, \qquad \mathrm{profit}_{t+1} = z_t \times R^{e}_{t+1}$$

where $S_t$ is the ten-year yield minus the cash rate, the bar and $\mathrm{sd}$ are its average and spread over the
last ten years, and $R^{e}$ the bond's return over cash. Economically: bet on bonds when the curve is steep **for
its own recent history**, against them when it is flat.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Is bond timing real or a gift of falling yields? | One regime proves nothing |
| Observable proxy | Curve, bond trend, stocks, commodities | Four known signals, not new ones |
| Construction | Ten-year z-scores, capped, no tuning | The window is a choice, shown to matter little |
| Test statistic & null | Sharpe ratio against zero | Bond exposure is near zero, so zero is the right line |
| Result | Curve alone: 0.64 in 1950–81, 0.38 in 1981–2019, 0.50 overall. Bond trend 0.74, 0.49, 0.59. All four 1.09, 0.73, 0.87 | The new sample is better than the old |
| Interpretation | Slow information, not risk | Best when bonds move a lot |

## Evidence standard
- **In-sample vs OOS:** 1950–81 is new for all four signals; every Sharpe ratio there is at least 0.34.
- **After costs** of 0.06% a trade: all four 0.83.
- **By country, curve alone:** US 0.44, Australia 0.35, Germany 0.32, Canada 0.29, Japan 0.21, **UK 0.17**; two of six not significant.

## Economic mechanism
- **Type:** the authors see slow reaction, because the gains do not come in bad times (1.02 in low growth, 0.76 in high).
- **Limits to arbitrage:** small per market (a Sharpe of 0.3); needs many countries.

## Implementation reality
- **Costs / turnover:** low; futures since 1990 give 0.63 before costs and 0.58 after.
- **Decay / crowding:** 0.38 after 1981 for the curve, against 0.64 before.

## What to watch (numbers, not adjectives)
- Average bond return over cash: −0.3% a year in 1950–81 and 3.9% in 1981–2019 (Sharpe −0.07 and 0.78). Holding bonds paid in one half only; the timing paid in both.

## Practitioner mindset captured
- Find the sample in which holding the asset lost money, and test the timing rule there.

## Connection to our platform (required)
- **Duration-carry sleeve (`duration_carry_sleeve` in the draft `base_book.py`, PR #272; signal of `duration_carry_ts_idea049`)** — *validates in part* — same direction, different form: we use the slope plus roll-down in five US maturity buckets, sized by carry over volatility; they compare the curve with its own ten-year history in six countries. They time one country's duration; we mostly hold it.
- **Our adversarial review (2026-11-01, no-go)** — *consistent* — US only, one regime, and the timing part of our score was small (IC +0.043, $t$ 0.74). Their own US figure, a Sharpe ratio of 0.44, gives a $t$ of only about 2 in 20 years if all goes as expected.
- **Trend sleeve** — *validates* — an independent house finds bond trend at 0.74 before 1981, which no earlier trend paper used for bonds.
- **Data** — *gap* — we hold no foreign government bond returns. Six countries carry the result; with one, expect about half.

## Critique / anti-patterns
- **House interest** — yes. **Publication** — they count every variant in an appendix, which is the good habit.

## Competing perspectives
- **[thornton_valente2012](paper_notes_thornton_valente2012.md)** — US forward-rate signals add nothing for an investor after 1970.
- **[koijen_carry_2018](paper_notes_koijen_carry_2018.md)** — US maturities: Sharpe 0.60 against zero, 0.31 against the carry's own average, and 0.57 for just holding.

## How to validate or challenge
The z-score form on US data from 1962 with our FRED curve would be a new card with its own count, not a change to the book.

## What to do next (learning, not trading)
- [ ] If the carry sleeve stays, say in the proposal which part is held duration and which is timing, with this paper behind the second.
