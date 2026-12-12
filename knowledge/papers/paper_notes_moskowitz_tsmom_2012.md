# Paper Notes: Moskowitz, Ooi & Pedersen (2012) — Time Series Momentum

- **Source:** *Journal of Financial Economics* 104(2), 228–250, DOI 10.1016/j.jfineco.2011.11.003
- **Venue / type:** journal article, university authors, two of them also at AQR
- **Read on:** 2026-03-29, re-read against the published text 2026-12-13. **What was read:** the full article
- **Surfaced in:** *Expected Returns* (Ilmanen); re-checked for the base book (`base_book_v1`, goal G125)
- **One-line claim:** in 58 futures and forwards from 1985 to 2009, a market that rose over the last twelve months tended to rise in the next one; betting on that at equal risk had a Sharpe ratio above one, before costs.
- **Decision it changes:** this is the discovery paper. It defines the rule; it cannot count as evidence outside its own sample.

> **Correction, 2026-12-13.** Removed from the earlier version because the paper does not say them: "1.4% a month, Sharpe 1.28 rising to 1.5"; skipping the last month; a portfolio run at 40% volatility; "50% to 75%" of fund returns explained; a Fung–Hsieh seven-factor test; "+18% in 2008"; "+0.5% a month in the worst tenth". **The six "key quotes" were not in the paper** (we searched the text for each: no match) and are deleted. Do not cite them from anywhere else.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 5 | 5 | 4 |

_Rationale:_ clean and widely copied; before costs, one 25-year sample, and later work doubts the predictive part.

## Core focus & narrative
Momentum was about winners against losers. The authors ask a simpler question of each market alone: does its own past
year say something about its next month? They find yes in every class, and then a partial reversal after a year.

## Methodology & assumptions
- **Data / sample:** 24 commodities, 12 currency pairs, 9 equity indices, 13 government bonds. Data from January 1965; main results January 1985 to December 2009.
- **Method:** pooled regressions of scaled returns on their lags; then the rule: sign of the full past twelve months (no month skipped), hold one month, each position at 40% yearly volatility.
- **Key assumption:** prices move together only a little, so pooling 58 markets adds power.
- **Alternative shown:** always long at the same risk, market by market.

## Key math

$$r^{\mathrm{TSMOM}}_{t,t+1} = \frac{1}{N_t} \sum_{i=1}^{N_t} \mathrm{sign}\left( r_{i,t-12,t} \right) \frac{40\text{ percent}}{\sigma_{i,t}} r_{i,t,t+1}$$

where $r_{i,t-12,t}$ is market $i$'s past twelve-month excess return, $\sigma_{i,t}$ its volatility known at $t$ and
$N_t$ the number of markets. Economically: one equal-risk bet per market. Because the markets differ, the whole
portfolio has only 12% volatility, not 40%.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Does a market's own past predict it? | Efficient prices say no |
| Observable proxy | Sign of the past year | Could be a hidden average return |
| Construction | 58 equal-risk bets | Scaling does part of the work |
| Test statistic & null | $t$ of pooled lags; alpha against stock factors | Pooled $t$ 4.34 at twelve months; its honest critical value is disputed |
| Result | Alpha 1.58% a month, 4.75% a quarter; Sharpe above one, about 2.5 times that of equities; all 58 markets positive, 52 significant at 5% | Before costs |
| Interpretation | Slow reaction first, too much later | Speculators earn it, hedgers pay |

## Evidence standard
- **In-sample vs OOS:** 1966–1985, with fewer markets, has a Sharpe ratio of 1.1. That is their own check.
- **Against always long (the test that matters to us):** alpha positive in 90% of the markets, but significant in only 26% of those.
- **Against ranking momentum:** beta 0.66 ($t$ 15.17), R² 44%: related, not the same.

## Economic mechanism
- **Type:** mispricing plus some insurance: hedgers pay speculators to carry their risk, and speculators ride the trend while hedgers lean against it.
- **Payoff:** like a straddle: best in large moves either way. It gained in October to December 2008, lost in the third quarter of 2008 and again in March to May 2009, when markets turned.

## Implementation reality
- **Costs / turnover:** not charged. See [hurst2013](paper_notes_hurst2013.md) and [hurst2017](paper_notes_hurst2017.md) for the haircut.
- **Decay / crowding:** after costs and fees the family of rules earned 0.41 in 2010–2016 (century study).

## What to watch (numbers, not adjectives)
- **Trend funds:** R² on this rule 33% for the managed-futures index (beta 0.55, $t$ 9.60) and 14% for global macro (beta 0.32, $t$ 5.64), 1994–2009. A third, not most.
- **Turning points:** the rule is slow, so a fast fall and rebound hurts it.

## Practitioner mindset captured
- Size by risk before you look for skill; otherwise the most volatile market decides the result.

## Connection to our platform (required)
- **Trend sleeve (`base_book_v1`)** — *same mechanism, not evidence for the tier* — the rule was born in this sample. The two studies outside it are [lemperiere2014](paper_notes_lemperiere2014.md) and [baltussen_martens_penninga2021](paper_notes_baltussen_martens_penninga2021.md) (bonds).
- **`tsmom_12_1_track_a` (FAIL)** — *consistent* — we skipped the last month, the paper does not. Our alpha against holding was 0.28% a year ($t$ 0.55), in line with the paper's own weak test against always long.
- **Trend gate on stock funds (PASS)** — *consistent* — smaller losses in bad months, same Sharpe ratio.
- **Our data** — the platform now holds verified futures chains (CME and the pysystemtrade history), so "no futures data", as the old note said, is no longer true.

### From the first reading (*Expected Returns*)
- Ch14: momentum next to carry and value as a lasting source of return; the trend version needs no ranking, so it works on one asset. Ch18: trend following as protection that is paid for in choppy markets rather than by a premium; it fails in a fast crash.

## Critique / anti-patterns
- **Cost-blind** — yes. **Regime-narrow** — 25 years, bonds rising throughout.

## Competing perspectives
- **[huang2020](paper_notes_huang2020.md)** — on the same markets the pooled $t$ is not significant once markets may have different averages.

## What to do next (learning, not trading)
- [ ] None. Read next: [hurst2017](paper_notes_hurst2017.md), [daniel_moskowitz_crashes_2016](paper_notes_daniel_moskowitz_crashes_2016.md).
