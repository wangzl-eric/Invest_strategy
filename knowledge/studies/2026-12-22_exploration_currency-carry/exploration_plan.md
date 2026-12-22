# Exploration plan (G244): what does currency carry pay for?

2026-12-22, researcher session rf-team-g160-bond-state (Claude), on the research lead's plan (`2026-12-22_G244/plan.md`).
Card IDEA-067, narrowed to currencies. **This file is committed and pushed before any data of this goal is read.** No
counted look, no screen, no trial, no verdict changes. The owner is asked after the page.

## The one construct (fixed now, not searched)

Eight CME currency futures: 6A 6B 6C 6E 6J 6M 6N 6S. **Gap** = the field `carry` of `curve_features` (annualised log gap
between the front and the next quarterly contract; positive when the currency's rate is above the dollar's), as it stands
that day. No 12-month mean. At a month-end the eight are ranked on the gap; the book's weights are (rank - 4.5) / σ, with σ
the currency's own trailing 252-session volatility of held-contract returns, and then the average is taken off so that the
positions sum to zero.

## What may not be computed

No return sorted by the score, in any table, chart, notebook cell or test: no top against bottom return, no correlation or
slope between the gap and a later return, no return series of the book above. Two places come close, both on the lead's
plan, and are said on the page and on the card as **seen**:

- link (c) compares the top three and the bottom three **on the worst share days only** (a risk measure, not the pay);
- panel 7 splits each currency's own return into gap received and exchange-rate move, in alphabetical order, with nothing
  ordered by the gap and no line fitted.

A third is named here before it is run: panel 8 asks how close the ranking is to 12-month momentum. The gap ranking moves
slowly, so a high number there would also say that high-gap currencies have risen. It is computed because the plan asks for
it; it is read as overlap of two signals, and written on the card as seen.

## Data and windows

| data | dataset | use |
|---|---|---|
| chains of 6A 6B 6C 6E 6J 6M | `databento/futures_chain/cme_fx/1d` (signed 2026-12-07) | gap and held-contract returns |
| chains of 6N 6S | `databento/futures_chain/cme_ext/1d` (signed 2026-12-07) | the same |
| 3-month rates of AU CA CH DE GB JP (`IR3TIB01xxM156N`, monthly) | `fred/macro/global/native` (signed: SL-008 and 2026-12-22) | data check of the gap |
| `DTB3`, `DGS2`, `CPIAUCSL`, Fed target or effective rate | the same | dollar leg of the check, macro panel |
| CFTC traders in financial futures | `official/positions/cftc_cot/native` (signed 2026-12-07) | link (b) |
| SPY total return | `yfinance/bars/etf_us/1d` (signed) | link (c) |

Exchange-rate data from 2010-06 to 2025-09-30 only (RES-003 before, the holdout after); everything else stops at
2025-09-30 too. CFTC positions are paired with the gap of the same as-of Tuesday (a description of who held what, not a
signal; for anything that acts it would be known a week later). FUT-KI-8 is about 2026 and does not reach this window. The
OECD rates are compared month by month with the gap of the same month, without the publication shift (two measurements of
one month, no signal). New Zealand and Mexico have no OECD series here: said, not substituted.

Nothing derived from CME settles goes into git: the script writes to `data/` (git-ignored), the notebook is committed with
the withheld line, and the README, findings and card carry words only for those numbers.

## Three links, rules written now

| link | question | holds if |
|---|---|---|
| a. pay | How big is the gap between the mean of the three highest and the mean of the three lowest currencies at each month-end? | at least 2% a year in at least half of the month-ends 2010-06 to 2021-12 |
| b. payer | Do leveraged funds hold the high-gap currencies, and dealers the other side (net position / open interest)? | the median over the weeks of the rank correlation between gap and leveraged funds' net is above zero, and the dealers' is below zero |
| c. risk | On the worst 5% of days for SPY (2010-06 to 2025-09), do the high-gap currencies fall more than the low-gap ones? | the mean same-day move of the top three (ranked at the previous month-end) is below that of the bottom three, in both halves of the sample (cut at the middle date) |

For (a) also: the book's gap divided by its ex-ante volatility (weights times the trailing 252-session covariance; no
realised book return). What the trade pays if exchange rates stand still; a size, no pass chance.

**Order:** panels 1 and 2 first. If link (a) fails, stop and report to the research lead before anything else is built.

## Panels

1. Each currency's gap against the dollar, eight small panels on one scale, with the OECD rate minus DTB3 for the six that
   have one (Germany for the euro). This is also the data check: where the two differ and why.
2. Link (a) through time; which currencies were at the top and at the bottom each year; the Fed's hiking and cutting periods.
3. Link (b): leveraged funds and dealers, per currency, and through time for the yen and the peso.
4. Daily and monthly returns of each currency against the normal curve: skewness, excess kurtosis, the five worst and five
   best days with what happened (January 2015 franc, June 2016 pound, November 2016 peso, March 2020, August 2024 yen are
   checked in the data, not assumed).
5. Link (c), and each currency's correlation with SPY in calm months and in stress.
6. Three squeezes day by day: August 2015, March 2020, July to August 2024. The eight prices rebased, small panels,
   alphabetical.
7. What each currency paid: gap received, exchange-rate move (total less gap received, so it also holds the small effect of
   a moving curve), total; 2010-06 to 2021-12 and 2022-01 to 2025-09 apart; alphabetical.
8. How long a currency keeps its rank, and how close the ranking is to 12-month momentum.
9. Macro: the US two-year yield, US inflation and the one NBER recession against the gaps.

The page ends with what holds, what does not, and two or three ideas for other cards.

## Page

`2026-12-22_IDEA-067_货币利差_数据探索.html` (the card's exploration page, named as DX178 names one), in this folder's
`data/` and copied to `~/PA Investment/研究报告/`. Plain Chinese, conclusion first, one scale per chart, 怎么看 and 说明什么
under each, readable at phone width.
