# EDA plan — IDEA-073 hedging pressure from the COT across commodity and Treasury ETFs

*Written 2026-12-07 (research team, researcher `ml-lit-basis`, goal G61). Committed and pushed **before** any
data run (DX42, design §3a step 3), and before the COT reports are downloaded. Anything added after the first
data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: descriptive panels and checks read to the exploratory cutoff 2025-09-30. No P7 look (§4).*
*What was already seen before this plan: no data of this card. No COT record has been loaded (the reports are
not yet in the lake) and no return of the 14 ETFs was read in writing the card or this plan. Known from earlier
work: [IDEA-061](../../reports/IDEAS.md#idea-061)'s triage (10 commodity roots, power 0.115, no data read),
[IDEA-065](../2026-12-01_eda_idea065_basis_momentum/)'s EDA on 8 of the same commodity curves (4.81 effective
bets over 8 roots), and G56's breadth read on the 39 CME roots.*

**Inputs.**

- *Positions:* the CFTC Commitments of Traders, futures only, ingested by G61 from the CFTC's historical files
  (free) into `official/positions/cftc_cot/native`: the legacy report (from 1986), the disaggregated report and
  the traders-in-financial-futures report (both from 2006-06). The ingest is verified before this EDA reads it:
  sha256 per file, records per report week, the open-interest identity of each row, and a sample of rows read
  back from the CFTC's public API.
- *Markets (14), by CFTC contract market code, each checked against its market name in P1:* gold 088691, silver
  084691, copper 085692, platinum 076651, palladium 075651, WTI crude 067651, natural gas 023651, corn 002602,
  soybeans 005602, wheat (SRW) 001602, 2-year note 042601, 5-year note 044601, 10-year note 043602, Treasury
  bond 020601. A market whose code changes in the history is joined only where P1 shows the old and new code
  cover the same contract; otherwise its earlier history is dropped and counted.
- *ETFs (14, one per market):* GLD, SLV, CPER, PPLT, PALL, USO, UNG, CORN, SOYB, WEAT, SHY, IEI, IEF, TLT;
  daily total returns from the lake (`load_etf_panel`). The last of them starts in 2011-09 (SOYB, WEAT), so
  rows that need all 14 run from 2011-10 to 2025-09; rows on positions alone run from 2006-06 (the 2006 reports
  start) or 1990 (legacy) as stated per row.
- *Curves:* `curve_features` of the 14 CME roots (GC, SI, HG, PL, PA, CL, NG, ZC, ZS, ZW, ZT, ZF, ZN, ZB) from
  `databento/futures_chain/cme/1d` and `cme_ext/1d`, point in time, for the `carry` column and the front leg.
- *Regimes:* `vol_spike`, `equity_bear`, `dollar_rally`, `post_2021`, `high_vol` from
  `alpha_research/signals/regimes.py`.

**Definitions fixed here.**

- *When a report can be used (point in time).* A report's positions are as of a Tuesday and published the Friday
  after (Monday in a holiday week). A report is used from the first session on or after its as-of date plus 7
  calendar days (normally the next Tuesday). This costs a day against the Friday release and never uses a
  report before it was published, including in holiday weeks. Release dates are not read from the files.
- *Hedging pressure.* For market $i$ and report week $w$, from the legacy futures-only report:
  $HP_{i,w} = (CS_{i,w} - CL_{i,w}) / (CS_{i,w} + CL_{i,w})$, with $CS$ and $CL$ the commercial short and long
  positions (all months). It runs from $-1$ (hedgers all long) to $+1$ (all short); positive means the hedgers
  are net short and should pay the longs.
- *Score.* $S_{i,t}$ = the mean of the 52 most recent usable weekly $HP_{i,w}$ at session $t$; missing when fewer
  than 46 of those 52 weeks exist. Valued at month ends (the last session of each calendar month).
- *Speculator side.* $NC_{i,w}$ = noncommercial long minus noncommercial short, over open interest.
- *Months and regimes.* A month is in a regime state when more than half of its sessions are. A monthly ETF
  return compounds its daily total returns and needs at least 15 days.
- *Effective bets.* $(\sum \lambda)^2 / \sum \lambda^2$, $\lambda$ the eigenvalues of the correlation matrix of
  monthly returns.

## 1. Economic chain

- **Who:** commercial hedgers (producers, merchants, processors; in Treasuries dealers and asset managers among
  them) must fix prices whatever the expected return; speculators (noncommercials) take the other side for pay.
- **Pressure:** where the hedgers lean one way for long, the other side must be paid more; the lean differs
  across markets and moves over time.
- **Trace:** the hedgers' net position is mirrored by the speculators'; the lean goes with the curve (net-short
  hedging with backwardation) without being the curve read again; each ETF follows its market's futures closely
  enough to carry the payment.
- **Returns:** next-month ETF returns ranked across the 14 markets. That needs the 14 to be enough independent
  bets and the score to be more than a fixed tilt.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `commodity_hedgers_are_net_short` | who | Producers who sell output forward make commercials net short in most commodity markets most of the time | Share of legacy report weeks 1990-01 to 2025-09 with $HP > 0$, per commodity market (10); the 4 Treasuries reported, not counted | 7 or more of the 10 commodity markets net short in 60% or more of weeks | fewer than 5 of 10 reach 60% | descriptive |
| `speculators_take_the_other_side` | pressure | The hedgers' change in position is absorbed by speculators, not by small traders | Per market, correlation of weekly changes of commercial net and noncommercial net (both over open interest), 1990-01 to 2025-09; median over the 14 | median −0.7 or lower | median above −0.5 | descriptive |
| `lean_moves_across_markets` | pressure | The lean is not a fixed ordering of markets, so ranking it is not a fixed tilt | Month ends 2006-06 to 2025-09: rank autocorrelation of $S$ across the 14 at 12 months (mean over months); share of month ends each market is in the top or bottom third | 12-month rank autocorrelation under 0.7; 10 or more of 14 markets spend 15% or more of month ends in a top or bottom third | 12-month rank autocorrelation 0.85 or more | descriptive |
| `legacy_commercials_are_hedgers` | failure:commercial_mix ¹ | In commodities the legacy commercial class is mostly producers and merchants, not swap dealers laying off index longs | Weekly $HP$ from the legacy report against the same ratio from the disaggregated report's producer/merchant class, 2006-06 to 2025-09, per commodity market; median correlation over the 10 | median correlation 0.7 or more | median under 0.5 | descriptive |
| `lean_goes_with_the_curve` | trace | Net-short hedging comes with backwardation, without being carry read again | Month ends 2010-07 to 2025-09: cross-sectional rank correlation of $S$ with the roots' `carry`, median over months (all 14 roots with a carry value) | between 0.1 and 0.6 | median 0 or below (no link), or 0.7 or above (carry read again) | descriptive |
| `etfs_follow_their_futures` | trace | Each ETF carries its market's futures return closely enough to collect the payment | Per market, correlation of monthly ETF total return with the monthly return of the CME front leg (`curve_features`), from the ETF's first full month to 2025-09 | 0.8 or more in 12 or more of 14 | under 0.6 in 3 or more markets | descriptive |
| `fourteen_markets_are_enough_bets` | returns | The returns the score must rank are independent enough | Effective bets of the 14 ETFs' monthly total returns, 2011-10 to 2025-09; no score used | 6 or more | under 4 | descriptive |
| `lean_shrinks_after_2021` | failure:post_2021 | More index and trend capital absorbs hedging cheaply, so the leans narrow | Median cross-sectional standard deviation of $S$ in `post_2021` months (to 2025-09) over 2006-06 to 2020-12 months | ratio under 1.0 | ratio 1.0 or more | descriptive |
| `markets_fall_together_in_bear` | failure:equity_bear | In an equity bear market the 14 move together and the cross-section has less to sort | Mean pairwise correlation of daily ETF returns, 2011-10 to 2025-09, inside `equity_bear` months against outside | higher by 0.10 or more inside | difference under 0.05 | descriptive |
| `commodities_fall_together_in_dollar_rally` | failure:dollar_rally | A dollar rally pushes the 10 commodity ETFs together whatever the hedging | Mean pairwise correlation of the 10 commodity ETFs' daily returns inside `dollar_rally` months against outside | higher by 0.05 or more inside | difference 0 or below | descriptive |
| `speculators_cut_after_vol_spike` | failure:vol_spike | After a volatility spike speculators cut, so the side that is paid gives back | Pooled over the 14, change of $\lvert NC \rvert$ over the 4 report weeks after a week holding a `vol_spike` session, against all other 4-week changes, 1990-01 to 2025-09 | mean change lower by 0.01 or more after spikes | after-spike mean change no lower than the rest | descriptive |

¹ *Amended 2026-12-07 after the data run, link label only (was `who`):* the card's thesis lists the mixed commercial class as its fifth failure condition (not measurable as a regime; "the EDA reads them as a check"), and this row is that check. The EDA gate counts `failure:` rows against the thesis. Method, data, thresholds, result and the reading rule below are unchanged; the row's result was undecided before and after.

How the EDA's verdict on the card is read (fixed here): the mechanism is **supported** if
`commodity_hedgers_are_net_short`, `speculators_take_the_other_side` and at least two of the three trace rows hold;
**not supported** if `speculators_take_the_other_side` is refuted or `lean_goes_with_the_curve` reads carry again;
the cross-section is **too thin** if `fourteen_markets_are_enough_bets` or `lean_moves_across_markets` is refuted,
whatever the rest says; the ETF form is **broken** if `etfs_follow_their_futures` is refuted. A supported mechanism
still goes to the card's pass probability at the measured effective bets before any spec; this EDA writes and runs
none.

## 3. Standard panels

- **P1 signal and input audit** — required: COT coverage per market and report (weeks, gaps, duplicates, code and
  name continuity, the open-interest identity), the ingest's API read-back; the 14 ETFs' coverage, missing
  structure and sentinels; distribution, ACF and ADF of $HP$ and $S$; the score's start per market.
- **P4 events, regimes and change over time** — required: the owner's event list (anchors verified first); the
  cross-sectional standard deviation of $S$ by regime; 52-week rolling mean and mean breaks of $S$ per market.
- **P8 redundancy** — required: `redundancy` of $S$ against 12-1 momentum of the ETF, the root's carry, 252-session
  volatility and the ETF's beta to SPY, at month ends.
- **P2 linear relation** — not used: a regression of returns on $S$ in the same window says nothing about the
  premium, and a forward one is a predictive look.
- **P3 tails** — not used: the failure rows read the stress states directly.
- **P5 multi-asset rotation** — used (cross-sectional card): the 14 ETFs ranked by their past 21-session return,
  never by $S$; PCA stability of the 14 monthly return series.
- **P6 futures curve** — used: the 14 roots' `carry` and front leg, for `lean_goes_with_the_curve` and
  `etfs_follow_their_futures`.

## 4. P7 predictive looks (counted; at most 3)

- none

Reason, from numbers fixed before any data: a look reads 2011-10 to 2021-12, about 123 month ends with all 14
ETFs. A rank correlation across 14 names has a standard deviation near $1/\sqrt{13} = 0.28$ per date, so the mean
has a standard error near $0.28/\sqrt{123} = 0.025$, above the card's expected IC of 0.015 (expected $t$ about
0.6). The look could not tell the expected effect from zero, and it would add a trial to family `carry`.

## 5. Not covered

- Currency futures (six) are left out: no currency ETF is in the lake. Adding them is the first thing that could
  raise power, and an ingest the lead decides.
- Inventories (Gorton, Hayashi & Rouwenhorst's control) are not in the lake.
- The size of the ETFs' roll and fee drag is read only through `etfs_follow_their_futures`, not modelled.
