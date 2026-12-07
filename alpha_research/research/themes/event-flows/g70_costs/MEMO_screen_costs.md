# 2026-12-07: created by Claude (researcher event-flows, plan G70) — one-page memo for the owner on
# the screen's flat 5 bp cost, from measured per-ETF costs. Proposal only: no rule set, default or
# recorded result is changed.

# What an ETF trade costs us, and what the screen's flat 5 bp does

**For:** the owner, through the research lead. **Decision asked:** whether the screen should charge
each ETF its own measured cost (a new screen rule set, owner-only).

## The short answer

- A one-way trade in a typical lake ETF costs **about 2 bp today**, and **1.2 to 1.5 bp** in the four
  Treasury ETFs of IDEA-074. The screen charges **5 bp** for every ETF.
- The 2025 median one-way cost by asset class: cash 1.21, rates 1.24, credit 2.18, equity 2.19,
  commodity 4.82 bp. In 2025, 85% of the 114 lake ETFs cost less than 5 bp one way, 39% less
  than 2 bp and 7% less than 1 bp. In 2008, 76% cost less than 5 bp, and in 2020 75%.
- For a book that turns over a lot, the flat 5 bp decides the verdict. IDEA-074 turns over 95.5
  times a year: 5 bp costs it 478 bp a year, its measured cost about 130 bp. Its simulated
  pass probability at IC 0.03 is **0.01 at the flat 5 bp and 0.495 at each ETF's measured
  cost** (0.375 with the 2 bp floor proposed below, 0.205 at twice the measured cost).

## How the cost was measured

One-way cost = half the bid-ask spread + IBKR Pro tiered fees on one USD 25,000 order (the design
capital over four ETFs). Fees are 0.96 bp at the median ETF (1.12 bp at USD 5,000, 0.96 bp at
USD 100,000): mostly the per-share charges, so a low-priced ETF pays more.

**Today's spread is published.** Every US ETF issuer posts the median spread of the last 30
days (NBBO every 10 seconds). We read it for 79 of the 114 lake ETFs (iShares 56, SPDR 22,
Vanguard 1, as of 2026-12-04 to 06). Median full spread 2 bp: 30 ETFs at 1 bp or less, 54 at
2 bp or less, 70 at 5 bp or less; the widest are EZA and CWB at 21 bp.

**The daily-bar estimators the lead named do not work at these levels.** On our 2025 bars,
Abdi-Ranaldo (2017) reads 13.6 times the published spread at the median ETF and
Corwin-Schultz (2012) 11.4 times, with rank correlations of 0.19 and 0.24 across ETFs. The
reason shows on simulated days with no spread at all: both read the day's volatility, about
0.2 times (Abdi-Ranaldo) and 0.4 times (Corwin-Schultz) the daily standard deviation. At 100 bp
of daily volatility that is 21 and 41 bp of "spread" where there is none, and a real 1 bp spread
moves either estimate by less than its own year-to-year noise (6 to 7 bp for Abdi-Ranaldo).
They see a spread only when it is large next to the volatility: the cash ETFs (7 bp daily
volatility) read 0.6 bp against a published 1 bp. Of the 30 ETFs published at 1 bp or less,
Abdi-Ranaldo puts 3 within 2 bp.

**What does work from our own bars.** The bars are raw prices, so the one-cent tick is real:
one cent over the price is 0.95 times the published spread at the median ETF (rank correlation
0.47). A regression of the published spread on the tick, the median dollar volume and the
daily volatility (all from our bars) explains 53% of the log spread; left out one at a time it
misses by 0.7 bp at the median ETF and is within 1 bp for 67% of them. Each ETF with a
published value keeps its own level; the regression only moves it from year to year, never
below one tick. The 35 ETFs without a published value take the regression's level, which
under-reads the widest spreads (it gives CWB 3.1 bp and EZA 6.5 bp against a published 21).

## Share of the lake under 1, 2 and 5 bp one way, by year

| Year | ETFs | under 1 bp | under 2 bp | under 5 bp | median cost (bp) | under 5 bp by Abdi-Ranaldo |
|---|---|---|---|---|---|---|
| 2006 | 65 | 2% | 20% | 80% | 3.24 | 14% |
| 2007 | 74 | 1% | 23% | 81% | 3.08 | 1% |
| 2008 | 80 | 1% | 21% | 76% | 3.53 | 1% |
| 2009 | 82 | 0% | 15% | 65% | 4.26 | 6% |
| 2010 | 92 | 0% | 17% | 68% | 3.66 | 5% |
| 2011 | 98 | 1% | 21% | 69% | 3.50 | 7% |
| 2012 | 103 | 1% | 18% | 66% | 3.73 | 10% |
| 2013 | 106 | 1% | 20% | 68% | 3.58 | 9% |
| 2014 | 108 | 1% | 23% | 69% | 3.29 | 12% |
| 2015 | 108 | 1% | 20% | 64% | 3.71 | 9% |
| 2016 | 111 | 1% | 21% | 63% | 3.67 | 11% |
| 2017 | 112 | 2% | 25% | 72% | 3.21 | 13% |
| 2018 | 113 | 2% | 27% | 74% | 3.21 | 12% |
| 2019 | 113 | 2% | 26% | 74% | 3.09 | 10% |
| 2020 | 114 | 2% | 27% | 75% | 3.19 | 6% |
| 2021 | 114 | 8% | 37% | 84% | 2.52 | 9% |
| 2022 | 114 | 4% | 36% | 82% | 2.66 | 4% |
| 2023 | 114 | 5% | 36% | 82% | 2.74 | 11% |
| 2024 | 114 | 6% | 35% | 83% | 2.52 | 10% |
| 2025 | 114 | 7% | 39% | 85% | 2.22 | 9% |

Each year counts the ETFs listed that year (65 in 2006, 114 from 2020). The history is the
regression applied to each year's tick, volume and volatility, anchored on today's published
spreads: it is a model, not a measurement, and it widens spreads in a crisis only through
volatility and volume (a doubling of volatility adds about 20%). The last column is the same
share with the Abdi-Ranaldo spread, to show what the biased estimator would say.

## What the flat 5 bp does to a high-turnover spec

The screen nets cost out of the signal book and the baseline books, and the spanning gate asks
whether the net signal book beats the net baselines. The flat charge over-bills a spec by
(5 bp minus its measured cost) times its turnover. At a measured 1.5 bp that is about 14 bp a
year for a monthly book (turnover near 4), 175 bp for a weekly one (50) and 330 bp for a daily
one (95). A slow
spec barely notices; a fast one fails the spanning gate on cost alone. IDEA-074 is the case in
hand: its IC gate passes in 0.975 of simulated paths at IC 0.03, and its net book's median Sharpe is
-0.18 at 5 bp against 0.44 at the measured cost (gross 0.67).

| IDEA-074, IC 0.03 (200 simulated paths) | PASS | spanning gate | net Sharpe (median) |
|---|---|---|---|
| flat 5 bp (the screen today) | 0.010 | 0.010 | -0.18 |
| each ETF's measured cost (1.20 to 1.46 bp) | 0.495 | 0.635 | 0.44 |
| twice the measured cost | 0.205 | 0.240 | 0.21 |
| a 2 bp floor (2.0 bp for all four) | 0.375 | 0.470 | 0.33 |

At the measured cost the pass probability is 0.175 at IC 0.02, 0.72 at 0.04 and 0.805 at 0.05;
with no edge at all (IC 0) one path in 200 passes (0.005), so a cheaper cost does not let noise
through. The IC half-life gate (0.72 of paths at IC 0.03) becomes the binding one. This is
evidence for the cost rule, not a case for a slot: the lead has kept IDEA-074's spec off the
trial list as written (its evidence and the screen read different returns), and under a new rule
set it would be a new spec and a new counted trial.

## Proposal (the owner's decision; nothing is changed by this PR)

Screen rule set 3, for new specs only, the gates unchanged:

1. **Cost per ETF.** The screen charges each ETF its own one-way cost: half its latest published
   30-day median spread (the regression's spread where none is published), plus IBKR tiered fees
   on an order of the design capital over the spec's instruments.
2. **A floor of 2 bp one way.** It covers the opening auction (the screen fills at the open,
   the published medians are intraday) and crisis widening that the history above only models.
   For IDEA-074's four ETFs it is at or above the measured cost in every year but five
   (IEF 2007-2008 at 2.1-2.2 bp, IEI 2007-2009 at 2.0-3.0 bp).
3. **A yearly refresh** of the cost table from the issuers' pages, as a dated data-tracker event.
4. **A cost-stress line in every screen report**: the net Sharpe at twice the charged cost, shown,
   not gated.

Recorded screens keep rule set 1 or 2 and their 5 bp, as the rule-set convention requires. A spec
that failed on cost under 5 bp could be written again under rule set 3 as a new spec and a new
counted trial. The code is ready: `evaluate()` now takes a per-ETF cost (its default stays 5 bp).

## Limits

- Today's spreads are a 30-day snapshot (2026-12), rounded to 0.01% by iShares and SPDR (0.5 bp
  steps of half-spread); the past is a model.
- The screen trades at the open; neither the published medians nor the model measure the opening
  auction.
- Fees use today's IBKR schedule in every year; the SEC fee is the repo's 2026-10-24 estimate
  (0.14 bp, not re-checked).
- Market impact is left out: a USD 25,000 order is a small share of these ETFs' daily volume.

Files: `costs_g70.py` (estimators, model, fees, shares), `etf_year_costs.csv` (2,049 ETF-years),
`validation_2025.csv`, `issuer_spreads.py` and `issuer_spreads_20261207.csv`,
`power_measured_costs.py` and `power_measured_costs.json`, `costs_g70.json` (every number above).
