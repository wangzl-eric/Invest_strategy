# G53 plan: which market information moves first before drawdowns (DX71)

Written 2026-12-04 by researcher drawdown-leaders, committed and pushed before any data values were
read. Exploratory scan (DX45 lens: discovery, then confirmation, at most 3 candidates). No card, no
recorded screen, no review, nothing promoted. A confirmed leader becomes a card only through the EDA
path (DX42). Nothing after 2025-09-30. Lake only; FRED point-in-time shift on; no ingest.

## 0. Question and what a "yes" would mean

Before an asset's drawdown starts, does a free series move first, often and early enough to pay for its
false alarms and for the drift given up while out of the market?

A working leader earns by sidestepping part of a fall. It gives up the equity and credit risk premium
only while risk is visibly priced. The break-even is VERDICT-017: on a long-only book, time out of the
market costs the drift.

## 1. Thesis per candidate family (DX16)

| Family | Who moves first and why | What it earns | Fails when |
|---|---|---|---|
| credit | lenders reprice default and funding risk before equity holders | avoids the equity leg that follows | shock from outside (2020); central-bank backstop |
| volatility | option sellers charge more before spot breaks; term structure flattens | avoids the vol-up, price-down leg | vol spikes that mean-revert; calm tops |
| rates and curve | tightening and a flat curve raise discount rates and recession odds | avoids late-cycle falls | long and variable lags; bond-equity correlation flips (2022) |
| currency and liquidity | dollar or yen strength and a shrinking central-bank balance drain funding | avoids funding-driven selloffs | policy-driven moves with no stress |
| macro releases | claims, payrolls, output, housing turn before earnings fall | avoids recession drawdowns | releases are late and revised; markets move first |
| leadership ratios | cyclicals, small caps, banks, semis, EM weaken against defensives while the index still rises | avoids falls after narrowing leadership | long narrow bull markets keep it on (false alarms) |
| market structure | breadth narrows, dispersion, correlation, volume and range rise before the index breaks | same | sudden outside shocks |

## 2. Events

- Asset sets from `config/universe/core_etfs.yaml` (role core, 104). **Risk pool** (primary target) =
  every bucket except rates (`ust_*`, `us_aggregate`, `tips`, `mbs`, `munis`, `floating_rate`),
  `ig_credit`, and commodities proper (`gold`, `silver`, `crude_oil`, `natural_gas`, `platinum`,
  `palladium`, `copper`, `agriculture`, `wheat`, `broad_commodity`). Miners, HY, EM debt, convertibles,
  preferreds, bank loans, REIT stay in. **Other pool** (rates, IG, commodities) is counted, and scored
  only for confirmed candidates, descriptively.
- Series: `tr_index`. An **onset** at threshold θ ∈ {10%, 15%, 20%} is a date p whose close is the
  highest of the last 252 sessions (inclusive; 252 sessions of history required) and from which the
  index falls by at least θ before it closes above that level again. Peaks inside a bear market that are
  not 252-session highs are not onsets.
- Period of an onset = the period in which the θ fall is first reached, computed on data cut at that
  period's end: **discovery** reached by 2013-12-31 (onsets from 1997-01-01), **confirmation** reached
  2014-01-01 to 2021-12-31, **seen** reached 2022-01-01 to 2025-09-30.
- **Clusters** (independent episodes): sort all risk-pool onsets of one θ by date; a cluster starts at the
  first unassigned onset and takes every onset within 63 sessions of that first one (anchored, no
  chaining: chaining 80 assets would merge years into one). Clusters with fewer than 3 onsets are
  idiosyncratic and are dropped from scoring (counted in the event table).

## 3. Candidates, transforms, alarm

Daily, on the SPY session calendar; FRED forward-filled by availability date. Stress side `s` is fixed
here from section 1 (+1: high is stress; −1: low is stress). One side per series, no second side.

| Base series (s) | Family |
|---|---|
| log VIXCLS (+), log(VIXCLS/VXVCLS) (+) | volatility |
| BAA10Y (+), log HYG/IEF (−), log LQD/IEF (−) | credit |
| T10Y2Y (−), DGS10 (+), DGS2 (+), DTB3 (+), DFII10 (+), T10YIE (−) | rates and curve |
| DTWEXBGS log (+), DEXJPUS log (−), WALCL log (−), WRESBAL log (−), TLAACBW027SBOG log (−) | currency and liquidity |
| ICSA log (+), UNRATE (+), PAYEMS log (−), INDPRO log (−), HOUST log (−), RSAFS log (−), CPIAUCSL log (+) | macro releases |
| log ratios (−): XLY/XLP, XLI/XLU, XLF/SPY, SMH/SPY, IWM/SPY, EEM/SPY, RSP/SPY, XHB/SPY, IYT/SPY, XLB/GLD; (+): GLD/SPY, TLT/SPY | leadership ratios |
| breadth: share of core ETFs above their 200-session mean (−); share at a 252-session high (−); share more than 10% under their 252-session high (+); cross-sectional std of 21-session returns (+); average correlation of the nine 1998 sector SPDRs, 63 sessions (+); SPY volume, log 21-session mean (+); SPY (high−low)/close, 21-session mean (+) | market structure |

Transforms of each base series x (4): `z252` = (x − mean252)/sd252; `d21` = x − x(t−21); `d63`;
`dist` = x − max252(x). Each is multiplied by s. Plus `rvr` = realised volatility 21/252 sessions of
daily changes, side +, for SPY, EEM, TLT, GLD, HYG, XLF (returns), DEXJPUS (log changes), DGS10
(differences). Ratios and breadth use `tr_index` and only data up to t; share series use ETFs with the
history they need at t (at least 20 of them).

**Alarm** (one rule): on day t the signed value is at or above the 90th percentile of its own trailing
1260 sessions (including t; at least 252 values). No other percentile is tried.

## 4. Scoring (per candidate)

- Cells: H ∈ {21, 63} × θ ∈ {10, 15, 20}.
- **Hit** of an onset at p: an alarm on any day in (p−H, p]. Cluster hit = mean over its onsets; the
  cell's hit rate = mean over clusters. **Lead** = p − first alarm day in that window, over hits.
- An onset counts for a candidate only if the alarm is defined on all of (p−H, p] and inside the period.
- **Null**: the candidate's alarm series circularly shifted inside its own evaluation window by every
  offset of at least 126 sessions (onsets fixed). z = (hit − null mean)/null sd. A cell needs ≥ 3
  clusters. **S** = mean z over the evaluable cells; **p_S** = share of shifts whose mean z, computed the
  same way with one shift for all cells, is at least S. A candidate needs ≥ 6 clusters at θ = 10%.
- **At-high lift** (guards a mechanical bias: onsets are by construction 252-session highs): share of
  onset asset-days with an alarm on that day or the 20 before, divided by the same share over all
  252-session-high asset-days of the pool in the window. θ = 10%.
- **False alarms**: alarm episodes (alarm days, gaps ≤ 21 sessions merged). An episode is false if fewer
  than 10% of the risk-pool ETFs with history have a θ = 10% onset between its first day and 63 sessions
  after its last. Reported: share of days in alarm, episodes a year, false episodes a year, precision
  (alarm asset-days with a θ = 10% onset within 63 sessions over the base rate).
- **Limit**: days in alarm ≤ 20% and false episodes ≤ 2.0 a year.
- **Cost test**: the equal-weight risk pool (daily rebalanced), excess over DTB3. Rule: cash from the
  close after an alarm day until 21 sessions pass with no alarm; 5 bp per unit switched. Value = annual
  mean of (rule − holding). Positive passes. Also reported: Sharpe and max drawdown of both, time out.
  Single rule, no variants.

## 5. Controls (run before the real ranking)

- **Negative**: 1000 random AR(1) series, each φ drawn with replacement from the lag-1 autocorrelations
  of the real candidates' transformed series, seed 53, put through the same alarm, scoring and discovery
  rule on the real onsets (evaluation window = the whole discovery period). Reported: share passing the
  full discovery rule, share with p_S ≤ 0.05, and the 95th percentile of the best S among as many random
  series as there are real candidates.
- **Positive**: planted leader = AR(1) noise (φ 0.97, unit variance) plus a bump of +2.5 over the 21
  sessions starting L before the anchor of a share q of the θ = 15% discovery clusters; q ∈ {0.5, 0.75},
  L ∈ {21, 42}; 200 draws per cell; side +, transform = the series itself. Reported: detection rate
  (passes the discovery rule) and median S.

## 6. Selection, confirmation, seen

- **Discovery rule** (data to 2013-12-31): p_S ≤ 0.05, within the false-alarm limit, cost value > 0,
  at-high lift > 1. Rank passers by S; carry at most **3**, at most one per base series. None passes →
  nothing is carried and confirmation is not looked at.
- **Confirmation** (2014-01-01 to 2021-12-31, same code, trailing windows may reach back): confirmed only
  if p_S ≤ 0.05 **and** within the false-alarm limit **and** cost value > 0.
- **Seen** (2022-01-01 to 2025-09-30): once, confirmed candidates only, labelled seen. G49/G50 used these
  years; it can weaken a result, never support one.

## 7. Limits stated in advance

- Discovery has many tries (about 175 candidates). At p ≤ 0.05 several pass by luck before the other
  filters; section 5 measures how many. Only confirmation counts, and 3 tries at 5% is still a 14%
  chance of one false confirmation if independent.
- Confirmation holds few independent episodes (2015, 2018 twice, 2020, 2021): low power. "Not confirmed"
  is not proof that nothing leads.
- FRED history is the latest vintage: monthly and weekly macro series carry revisions (publication lag
  is handled, revisions are not).
- ETFs listed today (survivors); the pool grows over time.
- `blocked by:` long-history high-yield OAS (ICE BofA truncated, FRED-KI-1); MOVE; put/call and SKEW;
  CDS indices; financial-conditions indices; VIX futures curve before VXVCLS (2007-12); margin debt,
  fund flows, positioning, sentiment, earnings revisions. None is substituted.

## 8. Look log

| # | Date | What was read | Status |
|---|---|---|---|
| L0 | 2026-12-04 | Coverage only, before this plan: FRED series ids, first/last date, row count; first-bar year of the 104 core ETFs. No values, no returns | done |
| L1 | 2026-12-04 | Onset and cluster counts (all periods) | done |
| L2 | 2026-12-04 | Negative control (real discovery onsets, candidate autocorrelations); run once | done |
| L3 | 2026-12-04 | Positive control (planted leaders); run once | done |
| L4 | 2026-12-04 | Discovery scoring of 176 candidates (174 evaluable), data to 2013-12-31; run once; 1 passes (DGS2.d63) | done |
| L5 | 2026-12-04 | Confirmation of DGS2.d63 only, data to 2021-12-31; run once; not confirmed (p_S 0.148) | done |
| L6 | | Seen period, confirmed only | not run: nothing confirmed |
| L7 | 2026-12-04 | **Post hoc**: real against random distributions of S and cost value, rank correlation, family medians (saved results only, no new data) | done |
| L8 | 2026-12-04 | **Post hoc** (amendment 1): dollar rows of discovery, coverage dates, split by asset group; data to 2013-12-31。修订 1 作废后保留 | done |

Anything added after a data look is marked post hoc and is never the main evidence.

## 9. Lead amendment 1 (the dollar) — received after L4 and L5, so post hoc

作废（lead 16:18 更正）：本修订 16:15 发出，已在 L4（16:12）之后，未生效。L8 只看了发现段（到 2013-12-31），已经发生，所以保留记录；它不进任何规则。

The lead sent this after reading b2ec2c5 and the L1 commit 0d85050, to be written here before L4. It
reached the researcher only after L4 (commit 7442794, 16:12) and L5 (commit 20649eb, 16:14) had run
and been reported. Written 2026-12-04 16:16 SGT. It is therefore **not** a pre-registration. What was
already known when writing: only DGS2.d63 passed the discovery rule, so no dollar transform passed;
the four dollar rows of `results/discovery.csv` had not been read one by one.

Owner's question relayed by the lead: does the dollar move first?

- **H-USD**: broad dollar `DTWEXBGS`, side +, the four existing transforms, no new one.
- Priority rule as asked: take the dollar transform with the highest S (one per base series). If it
  passed the discovery rule but ranked below third, it takes the third slot (cap 3, DX45). If it did
  not pass, it is not carried to confirmation and the report says which filter stopped it. Because no
  dollar transform passed, this rule changes nothing already run; confirmation is not looked at again.
- The report gets a section on the dollar with the four transforms' discovery rows, and the first
  onset each transform can score. No substitute series for earlier years.
- **L8** (declared here, before it is computed): descriptive split of the dollar's discovery hit rates
  by asset group, data to 2013-12-31, same scoring code, clusters rebuilt inside the group: **non-US**
  = country and region equity buckets (the `INTL` set of the 2026-12-03 EDA) plus `em_local_debt`;
  **mixed** = global theme buckets (gold, junior gold, silver and copper miners, metals and mining,
  uranium, lithium, clean energy, infrastructure, agribusiness) plus `em_debt_usd`; **US** = every other
  risk-pool bucket. Hit rate, shifted base, median lead and cluster count only. It enters no rule.
