# Paper Notes: Hurst, Ooi & Pedersen (2017) — A Century of Evidence on Trend-Following Investing

- **Source:** *Journal of Portfolio Management* 44(1), Fall 2017, 15–29; open copy on AQR's site
- **Venue / type:** practitioner journal, authors at an asset manager (AQR) that sells trend funds
- **Read on:** 2026-12-13. **What was read:** the full article, with its tables and appendix
- **Surfaced in:** the evidence check for the base book (`base_book_v1`, goal G125)
- **One-line claim:** following the trend of the last 1, 3 and 12 months in 67 markets earned a Sharpe ratio of 0.76 after costs and fees from 1880 to 2016, and 0.41 in its last seven years.
- **Decision it changes:** put the prior for a trend sleeve at 0.3 to 0.4, the modern figure, not at the century's 0.76.

## Score (1–5; follow up only if ≥3 on all three)

| Credibility | Relevance | Actionability |
|:-----------:|:---------:|:-------------:|
| 4 | 5 | 4 |

_Rationale:_ our sleeve copies its signals, so nothing is closer; the house sells the product, and the early decades could not have been traded like this.

## Core focus & narrative
Trend following was published on data from 1985 on. Was that a lucky stretch? The authors rebuild futures and
cash-market prices back to 1880 and run the same three signals through wars, inflations and depressions.

## Methodology & assumptions
- **Data / sample:** 67 markets (29 commodities, 11 equity indices, 15 bond markets, 12 currency pairs), January 1880 to December 2016, monthly.
- **Method:** sign of the past 1, 3 and 12 month excess return; each position scaled to the same forecast volatility; the book scaled to 10%; equal weight on the three signals.
- **Key assumptions:** trading costs were twice today's level in 1993–2002 and higher still before; 2-and-20 fees are charged.
- **Alternative not taken:** long-only, or flat instead of short. They go short.

## Key math

$$w_{i,t} = \mathrm{sign}\left( r_{i,t-h,t} \right) \frac{\sigma^{*}}{\hat{\sigma}_{i,t}}, \qquad h \in \{1, 3, 12\} \text{ months}$$

where $r_{i,t-h,t}$ is market $i$'s excess return over the last $h$ months, $\hat{\sigma}_{i,t}$ its forecast
volatility and $\sigma^{*}$ the common risk target (our notation). Economically: bet the same amount of risk on every
market, in the direction it has been going.

## How the result was reached (derivation chain)

| Link | What the authors did | Why / what breaks it |
|------|--------------------|----------------------|
| Economic question | Do people react late and then follow? | Any single story is hard to test over a century |
| Observable proxy | Sign of past excess return | Simple, so little to tune |
| Construction | Three horizons, equal risk per market | Breadth: 67 markets |
| Test statistic & null | Net Sharpe by decade | Costs before 1990 are guesses |
| Result | Gross 18.0% a year, after costs 11.0%, after fees 7.3%, at 9.7% volatility: 0.76 | Positive in all fourteen decade blocks |
| Interpretation | Trends are a lasting feature of markets | The size has shrunk |

## Evidence standard
- **In-sample vs OOS:** everything before 1985 is outside the sample of [the 2012 discovery paper](paper_notes_moskowitz_tsmom_2012.md). But the two papers share an author (Pedersen) and a house (AQR), so this is new data from the **same team**, not an independent study.
- **By decade, after costs and fees:** 1880s 0.27; 0.73; 0.34; 0.13; 1920s 1.09; 0.74; 0.99; 1950s 1.45; 0.56; 1970s 1.70; 0.96; 0.98; 2000s 0.61; **2010–2016 0.41**.
- **By signal, 2010–2016, before costs:** one month 0.06, three months 0.30, twelve months 0.73.

## Economic mechanism
- **Type:** mispricing. Slow reaction first (anchoring, hedgers and central banks leaning against moves), herding later.
- **Why it should persist:** central banks and hedgers do not trade for profit; breadth and patience are scarce.
- **Limits to arbitrage:** a decade near zero ends most managers.

## Implementation reality
- **Costs / turnover:** costs and fees took 11 of 18 points over the century. The 1880s version was not tradable, as the authors say.
- **Decay / crowding:** returns are lower when markets move together; that was so from late 2008 to mid-2014.

## What to watch (numbers, not adjectives)
- Average single market about 0.4 before costs, so 18 ETFs in five clusters cannot give what 67 markets give.
- Positive in 8 of the 10 worst falls of the 60/40, which lasted about 15 months on average. Fast falls (1987) are the exception.

## Practitioner mindset captured
- Test a known rule on the years before it was known. Change nothing.

## Connection to our platform (required)
- **Trend sleeve (`base_book_v1`: `tsmom_sleeve` in the draft `base_book.py`, PR #272)** — *validates the rule* — same signs at 21, 63 and 252 sessions, same volatility scaling, long and short. The market list is the gap: 18 US-listed funds against 67 futures.
- **Three recorded screens (`tsmom_12_1_track_a`, `ewmac_multi_track_a`, `breakout_multi_track_a`)** — *challenges* — on the same 18 ETFs none beat simply holding them (spanning alpha 0.3% to 2.4% a year, $t$ 0.55 to 1.26). The paper's comparison is against zero, ours against holding.
- **Trend gate on five stock funds (PASS, 2026-10-24)** — *validates* — losses in the 60/40's worst months fell from 1.59% to 0.89% at equal volatility, with the same Sharpe ratio. That is this paper's crisis result, not its return result.
- **The book's weak window (2013–2025)** — *consistent* — 2010–2016 was the rule's weakest stretch since the 1910s.

## Critique / anti-patterns
- **Cost-blind** — no. **House interest** — yes. **Regime-narrow** — no.

## Competing perspectives
- **[lemperiere2014](paper_notes_lemperiere2014.md)** — an independent house, same finding, no costs.
- **[huang2020](paper_notes_huang2020.md)** — the return is there, but most of it is paid for holding markets that went up.

## How to validate or challenge
On our verified futures chains: the same rule on all roots from 2010, against always-long at equal risk. That is a counted trial, so it needs a card and the lead's go.

## What to do next (learning, not trading)
- [x] The "0.7 to 1.0" in the base book's proposal is gone (2026-12-13); the prior for the trend sleeve is 0.3 to 0.4.
