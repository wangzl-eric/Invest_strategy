# EDA — IDEA-073 hedging pressure from the COT across commodity and Treasury ETFs

*2026-12-07 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (none used) (lake only) · plan: [eda_plan.md](eda_plan.md) (committed and pushed before the COT reports were downloaded) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-073, reason in force: kept as an input only: known fixed traits explain 72% of its ranking, so it is nearly a fixed tilt.

**In one paragraph.** The data support the chain. Commercials are net short in 7 of 10 commodity markets in 60% or
more of weeks. Their weekly changes are mirrored by speculators (median correlation **−0.93** over the 14 markets).
The 14 ETFs track their CME front legs (monthly correlation 0.90 to 0.99). By the plan's reading rule the mechanism
is **supported**. The sort the card wants is a different matter. The 14-market ranking of the score is close to a
fixed ordering: 1-month rank autocorrelation **0.99**, 12-month **0.85**, a hair under the 0.85 refutation line. The
ranking is mostly the static split of metals, which commercials always short, against Treasuries, where they are net
long; four known traits plus a Treasury dummy explain 72% of its ranks. The 14 ETFs give **5.78** effective bets,
under the 6 the plan expected. No row here pairs the score with later returns.

## 1. Economic logic

The card's thesis: commercial hedgers fix prices whatever the expected return and pay speculators to take the other
side. The payment is a risk premium for bearing price risk. It should be largest where hedgers lean hardest, and it
should fail when index or trend capital absorbs hedging cheaply.

What the data add:

- **Who pays is visible, and differs by market.** Commercials are net short most weeks in silver (99.5%), platinum
  (96%), gold (82%), crude (79%), palladium (78%), soybeans (70%) and copper (62%). They are not in natural gas (42%),
  corn (58%) or SRW wheat (45%). In the four Treasury contracts they are net **long** most weeks (26% to 42% net
  short). There the legacy "commercial" class holds dealers and asset managers who own duration. By the card's
  logic, that makes the speculator the one paying, not the one paid.
- **The other side is the speculator.** Weekly changes in commercial net positions are mirrored by noncommercials in
  every market (correlation −0.84 to −0.97). Small traders absorb little.
- **"Commercial" is not always a hedger.** In crude oil the legacy hedging pressure correlates **−0.26** with the
  disaggregated producer/merchant class, and in natural gas 0.24. There swap dealers laying off index and client
  longs dominate the commercial line. The median over the 10 commodities is 0.69, just under the 0.7 the plan
  expected.
- **It is not carry read again.** The score's month-end rank correlation with the curve's carry is 0.12 (73% of
  months positive). It is linked to the curve but carries mostly its own information.
- **Weakest link: the score barely moves across markets.** Its level is a market's long-run lean. Taking out each
  market's own past mean (post hoc) leaves a ranking that still has 12-month autocorrelation 0.68.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the gap inside `vol_spike` is +0.0006 instead of +0.0012. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** markets_fall_together_in_bear (equity_bear), speculators_cut_after_vol_spike (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `commodity_hedgers_are_net_short` | who | producers who sell output forward make commercials net short in most commodity markets most of the time | fewer than 5 of the 10 commodity markets are net short (HP > 0) in 60% or more of weeks, 1990-01 to 2025-09 | holds — 7 of 10 commodity markets net short in 60% or more of weeks | share_net_short {'gold': 0.819, 'silver': 0.995, 'copper': 0.617, 'platinum': 0.961, 'palladium': 0.778, 'wti_crude': 0.788, 'natural_gas': 0.422, 'corn': 0.581, 'soybeans': 0.699, 'wheat_srw': 0.446, 'note_2y': 0.317, 'note_5y': 0.352, 'note_10y': 0.256, 'bond': 0.424}, weeks {'gold': 1788, 'silver': 1788, 'copper': 1788, 'platinum': 1788, 'palladium': 1714, 'wti_crude': 1787, 'natural_gas': 1781, 'corn': 1789, 'soybeans': 1789, 'wheat_srw': 1789, 'note_2y': 1777, 'note_5y': 1789, 'note_10y': 1789, 'bond': 1789}, commodity_markets_at_60pct 7 |
| `speculators_take_the_other_side` | pressure | the hedgers' change in position is absorbed by speculators, not by small traders | median over the 14 of the correlation of weekly changes (commercial net vs noncommercial net, over OI) is above -0.5 | holds — median correlation -0.93 | median_corr -0.932, corr_by_market {'gold': -0.969, 'silver': -0.935, 'copper': -0.944, 'platinum': -0.96, 'palladium': -0.905, 'wti_crude': -0.929, 'natural_gas': -0.948, 'corn': -0.951, 'soybeans': -0.936, 'wheat_srw': -0.922, 'note_2y': -0.858, 'note_5y': -0.91, 'note_10y': -0.841, 'bond': -0.842} |
| `lean_moves_across_markets` | pressure | the lean is not a fixed ordering of markets, so ranking it is not a fixed tilt | the 12-month rank autocorrelation of S across the 14 (mean over month ends 2006-06 to 2025-09) is 0.85 or more | undecided — 12-month rank autocorrelation 0.85; 14 of 14 markets reach 15% | rank_autocorr_12m 0.847, rank_autocorr_1m 0.991, share_in_top_or_bottom_third {'gold': 1.0, 'silver': 0.961, 'copper': 0.608, 'platinum': 1.0, 'palladium': 0.978, 'wti_crude': 0.599, 'natural_gas': 0.685, 'corn': 0.185, 'soybeans': 0.44, 'wheat_srw': 0.754, 'note_2y': 0.427, 'note_5y': 0.44, 'note_10y': 0.474, 'bond': 0.448}, markets_at_15pct 14, month_ends 232, first 2006-06, last 2025-09 |
| `legacy_commercials_are_hedgers` | failure:commercial_mix | in commodities the legacy commercial class is mostly producers and merchants, not swap dealers | median over the 10 commodity markets of the weekly correlation of legacy HP with producer/merchant HP is under 0.5 | undecided — median correlation 0.69 | median_corr 0.685, corr_by_market {'gold': 0.668, 'silver': 0.656, 'copper': 0.703, 'platinum': 0.471, 'palladium': 0.928, 'wti_crude': -0.255, 'natural_gas': 0.238, 'corn': 0.81, 'soybeans': 0.85, 'wheat_srw': 0.809}, weeks {'gold': 1008, 'silver': 1008, 'copper': 1008, 'platinum': 1008, 'palladium': 1008, 'wti_crude': 1008, 'natural_gas': 1008, 'corn': 1008, 'soybeans': 1008, 'wheat_srw': 1008} |
| `lean_goes_with_the_curve` | trace | net-short hedging comes with backwardation, without being carry read again | median month-end rank correlation of S with carry (2010-07 to 2025-09) is 0 or below, or 0.7 or above | holds — median rank correlation with carry 0.12 | median_rank_corr 0.12, mean_rank_corr 0.098, share_positive 0.73, month_ends 122, names_min 10, names_median 13.5 |
| `etfs_follow_their_futures` | trace | each ETF carries its market's futures return closely enough to collect the payment | the monthly ETF vs CME front-leg return correlation is under 0.6 in 3 or more of the 14 markets | holds — 14 of 14 at 0.8 or more; 0 under 0.6 | corr_by_market {'gold': 0.994, 'silver': 0.994, 'copper': 0.982, 'platinum': 0.977, 'palladium': 0.982, 'wti_crude': 0.941, 'natural_gas': 0.99, 'corn': 0.962, 'soybeans': 0.946, 'wheat_srw': 0.981, 'note_2y': 0.901, 'note_5y': 0.981, 'note_10y': 0.985, 'bond': 0.968}, months {'gold': 184, 'silver': 184, 'copper': 166, 'platinum': 184, 'palladium': 184, 'wti_crude': 184, 'natural_gas': 184, 'corn': 184, 'soybeans': 168, 'wheat_srw': 168, 'note_2y': 184, 'note_5y': 184, 'note_10y': 184, 'bond': 184}, markets_at_0_8 14, markets_under_0_6 [] |
| `fourteen_markets_are_enough_bets` | returns | the 14 ETFs' monthly returns give at least 6 effective independent bets (2011-10 to 2025-09) | the effective number of bets is under 4 | undecided — 5.78 effective bets from 14 ETFs | effective_bets 5.78, months 166, first 2011-12, last 2025-09, mean_pair_corr 0.157, max_pair_corr 0.968, pc1_share 0.29 |
| `lean_shrinks_after_2021` | failure:post_2021 | more index and trend capital absorbs hedging cheaply, so the leans narrow from 2021 on | median cross-sectional SD of S in post_2021 months over 2006-06 to 2020-12 months is 1.0 or more | holds — ratio 0.86 | ratio 0.861, median_post 0.217, median_before 0.252, months_post 57, months_before 175 |
| `markets_fall_together_in_bear` | failure:equity_bear | in an equity bear market the 14 move together and the cross-section has less to sort | mean pairwise daily correlation inside equity_bear months exceeds outside by under 0.05 | **refuted** — correlation 0.17 outside, 0.21 inside | inside 0.21, outside 0.173, difference 0.038, days_inside 43, days_outside 3444 |
| `commodities_fall_together_in_dollar_rally` | failure:dollar_rally | a dollar rally pushes the 10 commodity ETFs together whatever the hedging | mean pairwise daily correlation of the 10 commodity ETFs inside dollar_rally months minus outside is 0 or below | undecided — correlation 0.23 outside, 0.23 inside | inside 0.23, outside 0.228, difference 0.002, days_inside 477, days_outside 3010 |
| `speculators_cut_after_vol_spike` | failure:vol_spike | after a volatility spike speculators cut, so the side that is paid gives back | the mean 4-week change of |NC| after a report week holding a vol_spike session is no lower than the rest | **refuted** — difference +0.0012 | after_spike 0.0013, rest 0.0001, difference 0.0012, n_after 2442, n_rest 21498 |
<!-- eda-checks:end -->

**How to read the failure rows.** `holds` means the sentence in the row was seen. For `lean_shrinks_after_2021` that
is the failure appearing: the leans' cross-sectional spread is 0.86 of its earlier level from 2021 on. For
`markets_fall_together_in_bear` and `speculators_cut_after_vol_spike`, `refuted` means the failure was **not** seen.
The bear-market reading rests on 43 sessions (2022).

**By the plan's reading rule.**

- `commodity_hedgers_are_net_short` and `speculators_take_the_other_side` hold, and both trace rows hold
  (`lean_goes_with_the_curve`, `etfs_follow_their_futures`). The mechanism is **supported**.
- Neither `fourteen_markets_are_enough_bets` (5.78) nor `lean_moves_across_markets` (0.847) is refuted, so the rule
  does not call the cross-section "too thin". Both sit in their undecided band, and the second sits 0.003 from its
  refutation line.
- The "15% of month ends in a top or bottom third" bar is close to automatic with 14 names: the two thirds cover
  about 9 of 14 places. It says little.
- The ETF form is not broken.

**Run record.**

- On the first run, `build_context` stopped on a monthly-compounding error in `checks.py` before any check ran. The
  helper was rewritten as a sum of log returns; no definition, threshold or data choice changed.
- The second run treated the three grain markets' pre-1998 history under its old CFTC codes as missing.
- P1 then showed that the old codes (002601, 005601, 001601) carry the same market name and end on 1997-12-30, the
  week before the new codes start. The plan allows this join ("joined only where P1 shows the old and new code cover
  the same contract"), so they were joined and all eleven checks re-run.
- What the join changed: the three grains' 1990-1997 weeks are now in the 1990-2025 rows. Soybeans went from 67% to
  70% net short and wheat from 35% to 45%; the commodity count stayed 7. The median pressure correlation moved from
  −0.94 to −0.93, and the vol-spike difference from +0.0014 to +0.0012.
- Rows from 2006 on did not change.
- After the run, the plan's link label of `legacy_commercials_are_hedgers` was changed from `who` to
  `failure:commercial_mix` (plan note 1). The thesis lists the mixed commercial class as a failure condition and
  this row is its check; the EDA gate counts `failure:` rows. Nothing else in the row or in the reading rule changed.

## 3. Standard panels

**P1 signal and input audit.**

*The COT data.*

- Ingested by G61 from the CFTC's free history files: 63 files, three reports. Legacy has 293,429 rows from 1986;
  disaggregated 188,162 and financial 47,706, both from 2006-06.
- Verified **WARN** with 0 FAIL ([report](../../../data/verification/official/positions/cftc_cot/2026-12-07/report.md)).
  - sha256 per raw file; unique market-weeks; no negative positions; no report dated too soon.
  - The CFTC public API, a separate service, was read back on 105 sample values: 0 differ, 0 missing.
- What the WARN covers:
  - 1,598 legacy rows across all markets are off the open-interest identity by 1 or 2 contracts (rounding, 2010 on).
    None of them is in the 14 markets here.
  - Report gaps outside 5 to 9 days: 1.5% to 1.7% of gaps.
  - No golden values typed by hand.
- Sign-off is the owner's.

*Reporting calendar.*

- Before 1992 the reports were twice a month. Weekly reports run from 1992-10.
- 1,538 of the 14 markets' rows are not dated a Tuesday: the twice-monthly era plus holiday weeks.
- The plan's usage rule (as-of plus 7 calendar days) never needs the release date.

*Market coverage and names.*

- 1,714 to 1,789 report weeks per market, 1990-01 to 2025-09, after the grain join.
- Palladium has one 259-day gap.
- Exchange renames keep the code (crude "WTI-PHYSICAL" from 2022, copper "COPPER- #1" from 2022).
- From 2013-12 the CFTC split SRW and HRW wheat; code 001602 continues as SRW, the contract WEAT holds.

*The score.*

- $HP$ is weekly, bounded in $[-1, 1]$, with no undefined rows.
- Its 52-week autocorrelation runs from 0.06 (soybeans) to 0.76 (crude). A unit root is rejected at 5% in 11 of 14
  markets, not in gold, palladium or crude.
- $S$ starts 1993-07, 1998-11 for the grains before the join. At month ends from 2006-06 its mean runs from +0.51
  (platinum) to −0.11 (natural gas). The Treasury means sit between −0.03 and −0.05.

*The ETFs.*

- No interior gaps and no stale runs.
- CPER starts 2011-11-16, not 2011-09 as the plan assumed, so rows that need all 14 run from 2011-12.

![HP and S by market](eda_assets/p1_hp_by_market.png)

**P4 events, regimes and change over time.**

- *Event anchors.* 10 of the 16 anchors from 2011-10 on verify on the equal-weight 14-ETF basket. The five before
  2011-10 fall before the basket starts and are not read.
- *Cross-sectional spread of $S$ by regime.* It hardly changes: inside 0.244 to 0.249, outside 0.248 to 0.249.
  `post_2021` is more variable (sd 0.050 against 0.032).
- *Mean breaks.* The spread has breaks at 2012-01, 2018-07 and 2023-12. Segment means: 0.273, 0.246, 0.206, then
  0.306 from 2023-12. The post-2021 narrowing seen in the failure row reversed in 2024-25.
- *Per market.* Mean breaks of $S$ cluster in 2011, 2013-14, 2016-18 and 2023.

![lean over time](eda_assets/p4_lean_over_time.png)

**P8 redundancy** (month ends, ranks across the 14):

| trait | mean rank corr | t (NW) |
|---|---|---|
| beta to SPY (252 sessions) | **0.41** | 7.7 |
| 12-1 momentum of the ETF | 0.25 | 3.2 |
| carry of the root | 0.17 | 3.1 |
| 252-session volatility | 0.15 | 2.4 |

Residual share of the score's ranks:

- on the four traits plus a Treasury dummy: **0.28**;
- on the four traits alone: 0.41.

Most of the ranking is "commodity, not Treasury" and "which metal". Post hoc: once each market's own past mean is
taken out, the residual share is 0.49, with momentum (0.31) and carry (0.22) the closest traits.

**P5 rotation** (past 21-session return, never $S$):

- Rank correlation 0.90 at 1 session and 0.66 at 5. Both are high because the windows share days; longer lags would
  pair a past return with the next one and are left out.
- The first principal component of the 14 returns carries 26% to 33% over rolling 3-year windows.

![PCA](eda_assets/p5_pca_stability.png)

**P6 curves** (carry as a log, annualised):

- *Commodities.* Median carry is negative (contango) in all 10. Gold and silver are backwardated on under 1% of
  sessions, crude on 41%.
- *Treasuries.* Positive carry on 64% to 81% of sessions.
- *Missing carry.* The Treasury roots ZT and ZF have a month-end carry in only 62 of 183 months: their back quarterly
  often has no settle. The carry rank correlation therefore ran on a median of 13.5 names, at least 10.

![lean vs carry](eda_assets/p6_lean_vs_carry.png)

## 4. Failure conditions

| condition | proxy | seen? | numbers |
|---|---|---|---|
| index and trend capital absorb hedging, the leans narrow | `post_2021` | **yes, then reversed** | cross-sectional sd of $S$ 0.86 times its 2006-2020 level in `post_2021` months; the last mean segment (2023-12 on) is the widest of the four |
| everything falls together in an equity bear market | `equity_bear` | no | mean pairwise daily correlation 0.21 inside against 0.17 outside, on 43 sessions |
| a dollar rally pushes commodities together | `dollar_rally` | no difference | 0.23 inside and outside (477 sessions inside) |
| speculators cut after a volatility spike | `vol_spike` | no | the 4-week change of $\lvert NC \rvert$ after a spike week is +0.0013 against +0.0001 otherwise |
| the commercial line holds index-swap dealers, not hedgers | not a regime: read per market | **yes in crude and natural gas** | legacy against producer/merchant correlation −0.26 (crude), 0.24 (gas) |

## 5. Spec choices

No spec is written. If one ever were, the data force these choices; this EDA settles none of them:

- **Score.** The level of $S$ sorts mostly by a fixed tilt (long silver and platinum, short Treasuries). The
  time-varying part (the score less its own past mean) is the only candidate that is not a static tilt, and it is a
  new definition: a new card or a written amendment, not this card's sketch.
- **Treasuries.** The four Treasury markets carry commercials who are net long. Whether they belong in a hedging
  sort at all is a definition choice.
- **Commercial class.** In crude and natural gas the disaggregated producer/merchant line, not the legacy commercial
  one, measures hedgers. It starts 2006-06.
- **Inputs not there.** Currency ETFs (the six currency futures), a live COT source for a spec (`spec-check` item 5;
  the CFTC's Friday release is one), and ETF roll and fee drag, modelled only through the tracking correlation.

## 6. Prior and power

- *Expected effect.* Monthly cross-sectional rank IC 0.015 (card, written before any data; not revised, because
  nothing here looked at returns after the score).
- *Card's power read.* 0.134 at `n_trials` 12 on the closest universe table (`track_a`, 18 names).
- *By hand at 14 names.* A per-date rank-IC standard deviation of $1/\sqrt{13} \approx 0.28$ over the 123 training
  month ends gives a standard error near 0.025 and an expected $t$ near 0.6 (the plan's §4 arithmetic).
- *What this EDA adds.* Two things push the real power lower:
  - the breadth is 5.78 effective bets, not 14;
  - the score's ranking barely changes, so the monthly ICs are not independent draws: with a 1-month rank
    autocorrelation of 0.99 the effective number of distinct rankings is far below 123.
- `lead power` has no 14-name table and was not re-run.
- No one-sign check: it needs a predictive look.

## 7. Predictive looks

Predictive looks: 0

The plan used none (§4 of the plan: a look could not tell the expected effect from zero).

## 8. Conclusion

Recommendation: conditioner
Reason: the chain's links held (hedgers net short in 7 of 10 commodities, speculators mirror them at −0.93, a link to the curve that is not carry, ETFs that track their futures), but the 14-market ranking is nearly a fixed tilt (rank autocorrelation 0.99 at 1 month, 0.85 at 12; 72% of its ranks explained by four known traits and a Treasury dummy) on 5.78 effective bets, so a standalone sort reads below the 0.20 power line the card already misses; the hedging score, mainly its change against each market's own past, is better kept as a state input for the futures carry card IDEA-067 (G64, rank correlation with carry only 0.12) than screened on its own. **Corrected 2026-12-23 (G280):** 0.12 is the score's level; the change against each market's own past has 0.22 (section 3, P8). IDEA-067 is now currencies only and closed, so nothing is there to condition.
Concluded: 2026-12-07
Lead decision: conditioner (lead, 2026-12-08, G71). Kept as a conditioner input, not queued as a screen. Taken from the close memo of theme futures-premia (`alpha_research/research/themes/futures-premia/close_memo.md`): the lead column reads "accepted "conditioner"" for IDEA-073, and the memo adds that "the conditioner has nothing to condition, so it waits as an input card with its evidence" until a base card exists; the tracker's G71 entry says the same. The card carries no separate lead line. Record fix G203 (2026-12-21): this line was left "pending" when the decision was made; written by researcher session spare-1 as the lead's edit; no result, number or ledger row changed.
