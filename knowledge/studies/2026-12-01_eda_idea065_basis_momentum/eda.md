# EDA — IDEA-065 basis momentum across commodity curves

*2026-12-02 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (none used) (lake only) · plan: [eda_plan.md](eda_plan.md) (amended 2026-12-02, committed before any data run) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-065, reason in force: the curve effects are there, but nobody can be named who pays for them, and silver and copper cannot be scored, so six markets are too few to rank (lead, 2026-12-23).

**In one paragraph.** The 8 roots give **4.81 effective independent bets** (monthly first-leg returns, 184 months, 2010-06 to 2025-09). The score the card ranks can be computed for only **6 of them**: silver and copper never reach 230 usable days in 252, and those six give 4.20 bets (post hoc). By the plan's reading rule the mechanism is **supported** and the cross-section is not "too thin"; no row here says the score predicts returns.

## 1. Economic logic

The card's thesis: traders tied to a contract month (hedgers with delivery dates, index rolls) pay the speculators and intermediaries who clear that demand when their capacity is short. The payment is for a risk, and it should fail when capacity is pulled, when all commodities move together, when more capital learns the trade, or when one delivery squeeze fills the window.

What the data adds:

- **Calendar demand exists.** In all 8 roots the median front contract loses 60% to 82% of its open interest in the 20 sessions before it stops being the first leg. This does not show who pays or who is paid: expiry alone would produce it.
- **Strain shows in the spread.** The monthly first-minus-second return is larger in high-volatility months (median over roots 1.61 times; 6 of 8 roots above 1, copper 0.63 and soybeans 0.97 are not).
- **It moves with positions.** Large spread months come with 1.29 times the usual change in the first contract's share of open interest (natural gas 0.99 is the one root at or under 1).
- **It is its own input.** The score's median monthly rank correlation is 0.26 with 12-month momentum and 0.14 with carry.
- **Weakest link, unchanged.** No data here identifies the payer.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the reading is the same. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** imbalance_shrinks_after_2021 (post_2021).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `roll_demand_is_concentrated` | who | open interest leaves the front month in the 20 sessions before it stops being the first leg | fewer than 5 of 8 roots reach one half (median over contracts) | holds — 8 of 8 roots reach one half | median_share_left {'CL': 0.634, 'NG': 0.819, 'GC': 0.6, 'SI': 0.666, 'HG': 0.753, 'ZC': 0.725, 'ZS': 0.746, 'ZW': 0.821}, contracts {'CL': 183, 'NG': 183, 'GC': 92, 'SI': 76, 'HG': 76, 'ZC': 76, 'ZS': 75, 'ZW': 76}, roots_at_half 8 |
| `spread_moves_more_in_high_vol` | pressure | the first-second spread moves more in high-volatility months | median over roots of mean |monthly spread return| inside over outside high_vol is 1.0 or less | holds — median ratio 1.61 | median_ratio 1.61, ratio_by_root {'CL': 5.041, 'NG': 1.756, 'GC': 5.956, 'SI': 3.702, 'HG': 0.626, 'ZC': 1.4, 'ZS': 0.972, 'ZW': 1.474}, high_vol_months {'CL': 19, 'NG': 19, 'GC': 19, 'SI': 15, 'HG': 15, 'ZC': 19, 'ZS': 18, 'ZW': 19} |
| `spread_months_move_open_interest` | trace | a large first-second month comes with open interest moving between the two months | median over roots of the |share change| ratio (top fifth of |spread| months over the rest) is 1.0 or less | holds — median ratio 1.29 | median_ratio 1.29, ratio_by_root {'CL': 1.38, 'NG': 0.987, 'GC': 2.008, 'SI': 1.264, 'HG': 1.481, 'ZC': 1.14, 'ZS': 1.234, 'ZW': 1.322}, months {'CL': 183, 'NG': 183, 'GC': 183, 'SI': 149, 'HG': 149, 'ZC': 183, 'ZS': 167, 'ZW': 183}, median_first_leg_oi_share {'CL': 0.635, 'NG': 0.631, 'GC': 0.86, 'SI': 0.84, 'HG': 0.984, 'ZC': 0.691, 'ZS': 0.691, 'ZW': 0.71} |
| `score_is_not_momentum_or_carry` | trace | the score is not 12-month momentum or carry read again | the median month-end rank correlation with momentum or with carry is 0.7 or more | holds — momentum 0.26, carry 0.14 | median_vs_momentum 0.257, median_vs_carry 0.143, mean_vs_momentum 0.253, mean_vs_carry 0.129, months 172, scored_roots ['CL', 'NG', 'GC', 'ZC', 'ZS', 'ZW'] |
| `ranks_move_between_roots` | trace | the roots at the ends of the ranking change over time | fewer than 5 roots spend 10% of month ends at an end, or the 12-month rank autocorrelation is 0.7 or more | holds — 6 roots reach 10%; 12-month rank autocorrelation -0.04 | share_at_an_end {'CL': 0.552, 'NG': 0.837, 'GC': 0.372, 'ZC': 0.703, 'ZS': 0.698, 'ZW': 0.837}, roots_at_10pct 6, rank_autocorr_12m -0.042, month_ends 172, coverage_by_root {'CL': 1.0, 'NG': 1.0, 'GC': 1.0, 'SI': 0.0, 'HG': 0.0, 'ZC': 1.0, 'ZS': 1.0, 'ZW': 1.0} |
| `eight_roots_are_enough_bets` | returns | the 8 roots give at least 4 effective independent bets (monthly first-leg returns) | the effective number of bets is under 4 | holds — 4.81 effective bets from 8 roots | effective_bets 4.81, months 184, first 2010-06, last 2025-09, mean_pair_corr 0.229, max_pair_corr 0.767, pc1_share 0.35 |
| `score_lasts_a_month` | returns | the score's ranking lasts from one month end to the next | mean 1-month rank autocorrelation under 0.5 | holds — 1-month rank autocorrelation 0.87 | rank_autocorr_1m 0.869, pairs 171 |
| `vol_spike_reshuffles_ranks` | failure:vol_spike | a volatility spike reshuffles the ranking | the 1-month rank autocorrelation in months with a vol_spike day is no lower (difference 0 or above) | undecided — difference -0.01 | with_spike 0.862, without 0.873, difference -0.011, months_with 61, months_without 110 |
| `equity_bear_joins_the_roots` | failure:equity_bear | in an equity bear market the roots move together | mean pairwise correlation inside minus outside equity_bear is under 0.05 | holds — correlation 0.21 outside, 0.36 inside | inside 0.359, outside 0.21, difference 0.149, days_inside 56, days_outside 3807 |
| `imbalance_shrinks_after_2021` | failure:post_2021 | the imbalances are smaller from 2021 on (post_2021) | the cross-sectional spread of the score and the mean |monthly spread return| are both 1.0 or more of their earlier level | **refuted** — score dispersion 1.76, spread size 1.31 | score_dispersion_ratio 1.76, spread_size_ratio 1.31, spread_ratio_by_root {'CL': 0.666, 'NG': 1.477, 'GC': 0.783, 'SI': 0.863, 'HG': 1.161, 'ZC': 1.95, 'ZS': 1.636, 'ZW': 0.898}, months_post 57, months_before 115 |
| `score_is_not_a_few_days` | failure:delivery_squeeze | the 12-month score is not made by a few days | 3 or more roots have a median top-5-day share of one half or more | holds — 6 roots under one quarter, 0 at one half or more | median_top5_share {'CL': 0.116, 'NG': 0.143, 'GC': 0.12, 'ZC': 0.112, 'ZS': 0.161, 'ZW': 0.1}, roots_half_or_more 0, roots_under_quarter 6 |
<!-- eda-checks:end -->

**How to read the failure rows.** `holds` means the sentence in the row was seen. For `equity_bear_joins_the_roots` that is the failure appearing; for `score_is_not_a_few_days` it is the failure **not** appearing. `imbalance_shrinks_after_2021` is refuted: imbalances were larger from 2021 on.

**By the plan's reading rule:** pressure row holds and 3 of 3 trace rows hold → mechanism supported. `eight_roots_are_enough_bets` and `ranks_move_between_roots` are not refuted → not "too thin". Two things weaken that second half: `ranks_move_between_roots` ran on 6 scored roots, where "top two or bottom two" covers 4 of 6 places, so the 10% bar is close to automatic; and the 6-root bet count (4.20) is just above the line of 4.

**Run record.** On the first run `spread_months_move_open_interest` stopped on a missing-value type error in `checks.py`, with the other ten results already printed. The conversion was fixed (no definition, threshold or data choice changed) and all eleven were run again; the other ten numbers did not change. The same edit corrected one row's wording to the `post_2021` regime's start (2021, not 2022).

## 3. Standard panels

- **P1 signal and input audit.**
  - *Second leg.* Share of sessions with one: 100% for CL, NG, ZC, ZW; GC 97.6%; ZS 95.0%; **SI and HG 81.5% and 81.4%**. Their most usable days in any 252 is **209**, under the plan's 230, so both are unscored. The second leg is a serial month on 71.7% of copper's second-leg sessions, 13.3% of silver's, 5.3% of soybeans', 2.0% of gold's.
  - *Thin second months in metals.* Median open interest of the second leg over the first: HG 0.02, GC 0.21, SI 0.25, against 0.52 to 1.23 elsewhere; median volume ratio for HG 0.004.
  - *Hygiene.* No duplicate chain rows, no stale settle runs. One settle at or below zero (CL, April 2020); empty settles in the raw chain GC 3, SI 6; 2 gold second-leg days left out of the returns. Four sentinel values per root in first-leg volume, which no statistic here uses.
  - *Known issues.* VA-001: the first leg was already CLM2020 on 2020-04-17, so the negative CLK2020 settle is in neither leg. FUT-KI-3 (NG, 2010-11-24): neither leg was the expiring contract. VA-003: 2014-06-12 has first-leg returns for all 8; energy and metals have none 2014-09-23 to 25; on 2020-02-27 only copper has one, on 2020-06-30 no root. FUT-KI-2 is RTY only.
  - *Second source.* The platform's held-contract series (rolls on open-interest crossover) holds the same contract as the card's first leg on only **39% (NG) to 89% (HG)** of sessions; correlations 0.976 to 0.998. On shared-contract days the returns agree to 1e-8 on 98.2% to 99.5%, and all 192 gaps above 1 bp involve a settle published after its session date (the platform series is dated by availability). The plan expected gaps on roll days only; the difference is wider than that. `futures_returns` itself raises `TypeError` for a root with no EIA series (GC, SI, HG, ZC, ZS, ZW, and any root with `use_eia=False`), so the function it calls for the CME part was used.
  - *Distribution of $B$ and $d$.* Crude's $B$ has skew 17 and excess kurtosis 403: it peaks at 1.97 on 2021-04-21 and exceeds 0.5 on 8 sessions (2021-04-20 to 29), when the 252-session window starts in late April 2020. The 21-session autocorrelation of $B$ is 0.10 for crude, 0.75 for gas, 0.92 to 0.95 for the rest. A unit root is rejected at 5% for CL, NG, GC, ZS, not for ZC (p 0.19) or ZW (p 0.27). $d$ is very fat-tailed (excess kurtosis 23 to 1189) with autocorrelation near zero at 21 and 63 sessions; no weekday or month-end effect at 5%.
- **P4 events, regimes and change over time.** 11 of the 17 event anchors inside the data verify on the 8-root basket (the 3 before June 2010 are not read). Cross-sectional standard deviation of $B$, inside against outside: `high_vol` 0.049 / 0.039, `equity_bear` 0.050 / 0.040, `post_2021` 0.060 / 0.031, `vol_spike` 0.039 / 0.040. A constant mean is rejected for it and for the mean $\lvert d \rvert$ (CUSUM p < 0.001); breaks at 2021-04, 2022-04, 2023-06 for the former and 2016-12, 2020-03, 2021-03 for the latter. ![imbalance over time](eda_assets/p4_imbalance_over_time.png)
- **P8 redundancy.** Mean daily cross-sectional rank correlation of $B$: 12-month momentum 0.23, 12-1 momentum 0.19, carry 0.14, 252-session volatility −0.07, beta to SPY −0.13. The t-values in the notebook overstate (overlapping 252-session windows). With 6 names the residual share on all five traits cannot be computed; on momentum and carry it is 0.53.
- **P5 rotation** (past 21-session return, never $B$). Rank correlation 0.89 at 1 session and 0.65 at 5 (shared days make both high); a top-third leader stays a median of 2 sessions. Longer lags were left out: there the statistic pairs a past return with the next one, which would be a predictive look. First principal component of the 8 returns: 27% to 41% over rolling 3-year windows, loadings stable. ![PCA](eda_assets/p5_pca_stability.png)
- **P6 curves.** Median carry is negative (contango) in all 8; gold and silver are backwardated on under 1% of sessions. The first principal component of the leg returns carries 98% to 100% of each curve's variance, so the spread the score is built from is a small part of each root. Metals have almost no third leg. Gas and grain slopes are seasonal (gas median −0.35 in July, +0.08 in November). ![seasonality](eda_assets/p6_seasonality.png)

![score by root](eda_assets/p1_score_by_root.png)

### How many independent bets (post hoc except the first line)

| returns used | effective bets | months |
|---|---|---|
| 8 roots (the plan's row) | **4.81** | 184 |
| 6 scored roots | 4.20 | 184 |
| 8 roots, each month less the cross-sectional mean | 5.20 | 184 |
| 6 scored roots, less the mean (what a long-short sort holds) | 4.06 | 184 |
| 8 roots / 6 roots to 2021-12 (the training period) | 4.67 / 4.06 | 139 |

Over rolling 36 months the 8 roots range from 3.35 to 5.42 (median 4.82) and the 6 from 3.21 to 5.01 (median 4.29). The pairs that cost the most breadth: GC–SI 0.77, ZC–ZW 0.66, ZC–ZS 0.64, ZS–ZW 0.52. ![bets](eda_assets/bets.png)

## 4. Failure conditions

| condition | proxy | seen? | numbers |
|---|---|---|---|
| a volatility spike breaks the ordering | `vol_spike` | undecided | 1-month rank autocorrelation 0.86 with a spike, 0.87 without |
| a demand collapse moves everything together | `equity_bear` | **yes** | mean pairwise correlation 0.36 inside against 0.21 outside; only 56 sessions (19 in 2020, 37 in 2022) |
| the payment shrinks as capital learns it | `post_2021` | no (in the input) | score dispersion 1.76 times earlier, spread size 1.31 times. Post hoc: 1.98 without crude, 1.84 without 2020-04 to 2021-04, spread size 1.41 without 2020-03 to 05. By root the spread is smaller in CL, GC, SI, ZW. This says nothing about the premium itself |
| one delivery squeeze fills the window | not measurable ahead of time | not dominant | 5 largest days are 10% to 16% of the 252-session sum of $\lvert d \rvert$ in the 6 scored roots. The median hides single dates such as crude in April 2021 (P1) |

Post hoc on the pressure row: without 2020-03 to 05 the median high-volatility ratio is 1.48; crude's falls from 5.04 to 0.81, so crude's support for that row is one episode.

## 5. Spec choices

No spec is written. If one ever were, the data force four choices, none of which this EDA settles:

- **Universe.** The signed chain scores 6 roots. Scoring silver and copper needs more listed expiries than the chain keeps (a data pull, DX30) or a lower day count, which would be a rule changed after seeing the data and is not proposed.
- **Traded leg.** The score's first leg and the platform's held-contract series differ on 11% to 61% of sessions; a spec must say which it trades.
- **Extremes.** A difference of two compounded returns can jump far outside its range (crude, April 2021); ranking limits the damage, a size-based weight would not.
- **Inputs not there.** A second-month return in the signal bundle, a working `futures_returns` for non-EIA roots, a verified live source.

## 6. Prior and power

Expected effect: monthly cross-sectional rank IC 0.025 (card, written before any data; not revised, because nothing here looked at returns after the score). The card's pass probability reads below 0.20 at 8 names. At the 6 names the chain can score it is lower: by hand, a per-date rank-IC standard deviation of $1/\sqrt{5} \approx 0.45$ over 166 month ends (to 2025-03) gives a standard error near 0.035, an expected $t$ near 0.7, about a 0.22 chance of reaching $t = 1.5$ and 0.04 of reaching 2.5, before any baseline check. `lead power` has no 6-name table and was not re-run. No one-sign check: it needs a predictive look.

## 7. Predictive looks

Predictive looks: 0

## 8. Conclusion

Recommendation: conditioner
Reason: the chain's descriptive links held (calendar demand, a wider spread in high volatility, open interest moving with it, no overlap with momentum or carry), but the signed chain scores only 6 of 8 roots and a six-name sort reads below the 0.20 power line the card already misses at eight, so the score is better kept as a research input for a commodity book than screened on its own.
Concluded: 2026-12-02
Lead decision: close (lead, 2026-12-23). Stays closed. The curve effects are there, but nobody can be named who pays for them, and silver and copper cannot be scored, so six markets are too few to rank. It reopens if positions show who holds the strained side of the curve.

Earlier decision: close (lead, 2026-12-02)

*Note, 2026-12-23 (G280):* the 0.20 power line is history (abolished, DX165). What remains is the data limit, 6 of 8 roots scored; no return after the score was read, so the idea is untested, not refuted.
