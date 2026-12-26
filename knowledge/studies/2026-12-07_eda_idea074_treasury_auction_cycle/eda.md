# EDA — IDEA-074 Treasury auction cycle in Treasury ETFs

*2026-12-07 · researcher event-flows, plan goal G62 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed 9117306 before any data run) · checks: [checks.py](checks.py) · looks: [run_looks.py](run_looks.py), [p7_looks.json](p7_looks.json) · panels: [run_panels.py](run_panels.py), [data/panels.json](data/panels.json) · notebook: [eda.ipynb](eda.ipynb)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-074, reason in force: the recorded screen was not met: rank IC 0.016, half of what was expected, a gain that does not last one session, and the wrong sign from 2022 to 2025.

## 1. Economic logic

The Treasury sells a fixed amount of each note and bond on a date it announces a few days ahead,
whatever the price. Primary dealers bid for what end investors do not take at once and carry it
until those investors arrive; they ask a concession for that, built up before the auction and
handed back after it. The Treasury (through a higher clearing yield) and the investor who needs
the new issue on the day pay; the dealer, and anyone who lends balance sheet through the window,
is paid. It is a **risk premium** for carrying duration through a supply window, and it lasts
because the calendar is set by funding needs, not by price, while dealer balance sheets are capped.

What the data added. Every link of the chain holds in the lake, and the pressure is changing hands:
dealers took a median 46% of competitive awards in 2008–2014 and 21% from 2015 on (12% in 2025),
the 2015–2021 timing read is about two thirds of the full-sample one, and the concession at the
auction itself is smaller after 2015 in all four tenors. So the premium is still paid but is
increasingly earned by funds that buy at auction, which is the first failure condition at work, not
yet complete. Two overlaps qualify the reading: the 2-, 5- and 7-year auctions sit at month-end, so
the SHY and IEI scores move with the turn of the month (correlation 0.36 and 0.50), and payroll days
fall more often in the pre-auction window of SHY, IEF and TLT (correlation −0.22 to −0.26).

## 2. Implications: results

> Which day: `high_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `dealers_carry_the_supply` | who | Primary dealers take a material share of each auction, so they carry inventory | median share below 10% in every bucket | holds — every bucket's median dealer share in 20%-60% | median_by_bucket {'IEF': 0.287, 'IEI': 0.282, 'SHY': 0.386, 'TIP': 0.231, 'TLT': 0.241}, median_by_year {2008: 0.673, 2009: 0.487, 2010: 0.457, 2011: 0.488, 2012: 0.483, 2013: 0.443, 2014: 0.398, 2015: 0.34, 2016: 0.31, 2017: 0.284, 2018: 0.278, 2019: 0.246, 2020: 0.246, 2021: 0.206, 2022: 0.158, 2023: 0.133, 2024: 0.139, 2025: 0.115}, n_auctions 1501, first 2008-04-10 |
| `supply_is_large_and_regular` | pressure | Each bucket faces a steady cycle of large auctions | a bucket with fewer than 4 auctions a year in most training years | holds — counts and gaps against the plan's lines | auctions_per_year_min_2009_2021 {'IEF': 12, 'IEI': 23, 'SHY': 24, 'TIP': 8, 'TLT': 10}, auctions_per_year_median_2009_2021 {'IEF': 12.0, 'IEI': 24.0, 'SHY': 24.0, 'TIP': 12.0, 'TLT': 12.0}, median_gap_sessions {'IEF': 20.0, 'IEI': 18.0, 'SHY': 10.0, 'TIP': 20.0, 'TLT': 19.0}, offering_10y_equiv_bn_by_year {'2009': {'IEF': 240.1, 'IEI': 436.5, 'SHY': 228.8, 'TIP': 63.5, 'TLT': 386.2}, '2010': {'IEF': 262.9, 'IEI': 483.6, 'SHY': 224.4, 'TIP': 104.0, 'TLT': 502.7}, '2011': {'IEF': 261.9, 'IEI': 453.6, 'SHY': 199.2, 'TIP': 155.0, 'TLT': 502.7}, '2012': {'IEF': 261.9, 'IEI': 453.6, 'SHY': 199.2, 'TIP': 169.6, 'TLT': 502.7}, '2013': {'IEF': 261.9, 'IEI': 453.6, 'SHY': 194.7, 'TIP': 172.4, 'TLT': 502.7}, '2014': {'IEF': 261.9, 'IEI': 453.6, 'SHY': 172.8, 'TIP': 172.4, 'TLT': 502.7}, '2015': {'IEF': 261.9, 'IEI': 453.6, 'SHY': 148.8, 'TIP': 172.4, 'TLT': 502.7}, '2016': {'IEF': 251.0, 'IEI': 440.4, 'SHY': 148.8, 'TIP': 142.0, 'TLT': 469.8}, '2017': {'IEF': 250.0, 'IEI': 439.2, 'SHY': 148.8, 'TIP': 140.0, 'TLT': 466.8}, '2018': {'IEF': 275.8, 'IEI': 474.4, 'SHY': 196.8, 'TIP': 140.0, 'TLT': 544.6}, '2019': {'IEF': 297.6, 'IEI': 514.8, 'SHY': 232.8, 'TIP': 148.0, 'TLT': 610.4}, '2020': {'IEF': 374.1, 'IEI': 654.3, 'SHY': 277.8, 'TIP': 151.0, 'TLT': 1097.9}, '2021': {'IEF': 460.2, 'IEI': 877.5, 'SHY': 349.8, 'TIP': 168.7, 'TLT': 1467.2}, '2022': {'IEF': 405.7, 'IEI': 627.9, 'SHY': 270.3, 'TIP': 178.5, 'TLT': 1083.6}, '2023': {'IEF': 411.7, 'IEI': 585.0, 'SHY': 262.8, 'TIP': 183.4, 'TLT': 1038.9}, '2024': {'IEF': 474.1, 'IEI': 776.4, 'SHY': 367.2, 'TIP': 196.2, 'TLT': 1157.5}, '2025': {'IEF': 357.1, 'IEI': 592.2, 'SHY': 280.8, 'TIP': 169.0, 'TLT': 870.4}}, median_offering_bn {'IEF': 21.5, 'IEI': 35.0, 'SHY': 34.0, 'TIP': 12.0, 'TLT': 16.0} |
| `auction_clears_cheap` | trace | The auction clears at a yield above the market's the day before | mean below 0 in every tenor, or |t| < 1 in all four | holds — high yield minus previous-day CMT, bp | 10Y {'all': {'mean_bp': 0.275, 't': 0.85, 'n': 250}, 'to_2014': {'mean_bp': 0.386, 't': 0.87, 'n': 121}, '2015_on': {'mean_bp': 0.171, 't': 0.37, 'n': 129}}, 2Y {'all': {'mean_bp': 0.667, 't': 2.41, 'n': 279}, 'to_2014': {'mean_bp': 1.103, 't': 3.07, 'n': 150}, '2015_on': {'mean_bp': 0.159, 't': 0.39, 'n': 129}}, 30Y {'all': {'mean_bp': 1.092, 't': 2.44, 'n': 209}, 'to_2014': {'mean_bp': 1.673, 't': 2.4, 'n': 80}, '2015_on': {'mean_bp': 0.733, 't': 1.29, 'n': 129}}, 5Y {'all': {'mean_bp': 1.016, 't': 2.76, 'n': 271}, 'to_2014': {'mean_bp': 1.325, 't': 2.02, 'n': 142}, '2015_on': {'mean_bp': 0.677, 't': 2.65, 'n': 129}} |
| `etf_carries_the_auctioned_yield` | trace | Each ETF moves with the yield of the maturity auctioned into it | R² below 0.3 for any of SHY, IEI, IEF, TLT | holds — daily return on daily CMT change (bp), HAC lag 5 | SHY {'beta_per_bp': -0.00016444600857224914, 't': -96.04214409930255, 'r2': 0.8113141524854822, 'n': 5723}, IEI {'beta_per_bp': -0.0004133120366751391, 't': -120.35484579969771, 'r2': 0.9051164623895862, 'n': 4709}, IEF {'beta_per_bp': -0.0007216857001982843, 't': -144.77352013876936, 'r2': 0.9221040226795907, 'n': 5723}, TLT {'beta_per_bp': -0.0015966249611729462, 't': -92.48322974566751, 'r2': 0.8844566040257477, 'n': 5723}, TIP {'beta_per_bp': -0.0005043956188953117, 't': -39.59020786952515, 'r2': 0.5336869247854508, 'n': 5488} |
| `p7_1_within_etf_timing` (P7) | returns | P7-1: within-ETF timing | slope ≤ 0 | holds — slope > 0 with one-sided p ≤ 0.05 | slope 0.000414, t 6.71, p_value 9.45e-12, ic_mean 0.0492, n 22677, n_dates 4828, bh_adjusted_p 4.73e-11, ledger_id 32 |
| `p7_2_level_neutral_timing` (P7) | returns | P7-2: level-neutral timing | slope ≤ 0 | holds — slope > 0 with one-sided p ≤ 0.05 | slope 0.000183, t 6.14, p_value 4.2e-10, ic_mean 0.0371, n 22677, n_dates 4828, bh_adjusted_p 1.26e-09, ledger_id 33 |
| `p7_3_non_dealer_era` (P7) | failure:dealer_share | P7-3: the level-neutral read in 2015-2021 | — (failure-condition read) | holds — slope > 0 with one-sided p ≤ 0.05 | slope 0.000126, t 2.57, p_value 0.00504, ic_mean 0.0298, n 8810, n_dates 1762, bh_adjusted_p 0.0118, ledger_id 34 |
| `score_shape_and_costs` | returns | The score is tradable: both states common, costs well under the prior effect | cost per year above the prior gain in every ETF | undecided — long-flat (s+1)/2, 1 bp a side | SHY {'share_-1': np.float64(0.229), 'share_0': np.float64(0.348), 'share_+1': np.float64(0.423), 'switches_per_year': 63.7, 'cost_bp_per_year': 42.8, 'prior_gain_bp_per_year': 31.6, 'daily_sd_bp': 9.6}, IEI {'share_-1': np.float64(0.163), 'share_0': np.float64(0.597), 'share_+1': np.float64(0.24), 'switches_per_year': 46.8, 'cost_bp_per_year': 24.1, 'prior_gain_bp_per_year': 53.0, 'daily_sd_bp': 26.1}, IEF {'share_-1': np.float64(0.171), 'share_0': np.float64(0.614), 'share_+1': np.float64(0.214), 'switches_per_year': 32.4, 'cost_bp_per_year': 21.6, 'prior_gain_bp_per_year': 84.0, 'daily_sd_bp': 43.2}, TLT {'share_-1': np.float64(0.182), 'share_0': np.float64(0.619), 'share_+1': np.float64(0.199), 'switches_per_year': 31.5, 'cost_bp_per_year': 20.4, 'prior_gain_bp_per_year': 174.4, 'daily_sd_bp': 90.9}, TIP {'share_-1': np.float64(0.181), 'share_0': np.float64(0.608), 'share_+1': np.float64(0.211), 'switches_per_year': 31.4, 'cost_bp_per_year': 21.3, 'prior_gain_bp_per_year': 77.4, 'daily_sd_bp': 39.2} |
| `power_at_prior` | returns | The P7 reads can detect the prior effect (0.04 sd a session) | detection below 0.2 for both P7-1 and P7-2 | holds — detection at one-sided 5% | sample 2007-04-16 to 2021-12-31, n_dates 3707, draws 200, null_t_p5_p50_p95_P7_1 [-1.55, -0.01, 1.76], null_t_p5_p50_p95_P7_2 [-1.62, 0.0, 1.56], null_reject_rate [0.08, 0.045], planted_median_t [3.11, 5.81], detection_P7_1 0.945, detection_P7_2 1 |
| `dealer_share_falls` | failure:dealer_share | Funds buy more at auction over time, so the dealer share falls | — (descriptive) | holds — falls by 10 points or more? | median_2008_2014 0.464, median_2015_on 0.215, slope_per_year -0.0283, t -16.3, yearly {2008: 0.673, 2009: 0.487, 2010: 0.457, 2011: 0.488, 2012: 0.483, 2013: 0.443, 2014: 0.398, 2015: 0.34, 2016: 0.31, 2017: 0.284, 2018: 0.278, 2019: 0.246, 2020: 0.246, 2021: 0.206, 2022: 0.158, 2023: 0.133, 2024: 0.139, 2025: 0.115} |
| `qe_share_of_windows` | failure:qe_expanding | Fed purchases absorb supply in part of the sample | — (descriptive) | holds — share of score-nonzero sessions inside qe_expanding | SHY 0.408, IEI 0.422, IEF 0.41, TLT 0.454, TIP 0.408 |
| `noise_to_concession` | failure:high_vol | Rate news swamps the concession when vol is high | — (descriptive) | undecided — daily sd inside / outside high_vol | SHY {'sd_in_bp': 12.8, 'sd_out_bp': 8.8, 'ratio': 1.46, 'prior_bp_per_session_out': 0.35}, IEI {'sd_in_bp': 35.8, 'sd_out_bp': 23.4, 'ratio': 1.53, 'prior_bp_per_session_out': 0.93}, IEF {'sd_in_bp': 59.1, 'sd_out_bp': 39.0, 'ratio': 1.52, 'prior_bp_per_session_out': 1.56}, TLT {'sd_in_bp': 129.0, 'sd_out_bp': 80.4, 'ratio': 1.61, 'prior_bp_per_session_out': 3.21}, TIP {'sd_in_bp': 63.8, 'sd_out_bp': 32.6, 'ratio': 1.96, 'prior_bp_per_session_out': 1.3} |
| `front_end_pinned` | failure:zero_rates | At the zero lower bound the short buckets barely move | — (descriptive) | undecided — SHY sd inside under half outside? | SHY {'sd_in_bp': 6.6, 'sd_out_bp': 11.1}, IEI {'sd_in_bp': 23.1, 'sd_out_bp': 28.6}, share_SHY_auctions_in_zero_rates 0.436 |
| `dilution_bound` | failure:dilution | The ETF holds the whole bucket; the concession sits in the on-the-run issue | — (not measurable; R² is the upper bound) | undecided — not measurable from daily closes; R² of each ETF on its CMT change | SHY 0.811, IEI 0.905, IEF 0.922, TLT 0.884, TIP 0.534 |
<!-- eda-checks:end -->

How to read the methods (intuition first, DX85):

- *Cycle score.* Each Treasury ETF gets −1 on the sessions whose next return falls in the five
  sessions up to its bucket's auction, +1 for the five after, 0 otherwise. It is a calendar, not a
  forecast: from 2002 to 2025-09 about 16% to 23% of an ETF's sessions are −1 and 20% to 42% are +1.
- *Within-ETF read with fixed effects (P7-1).* Each ETF's average return and average score are
  taken out first, so an ETF that simply drifts up (bonds did, 2002–2021) cannot pass for timing;
  only "better than its own average after its auction, worse before" counts (VERDICT-014). The slope
  of 0.000414 means about 4.1 bp a session above the ETF's own mean after the auction and 4.1 bp
  below before it, at an 8% vol target.
- *Vol scaling.* Each next-day return is divided by the ETF's trailing 63-day volatility and set to
  an 8% annual target, so TLT (daily sd 91 bp) does not drown SHY (10 bp) in the pooled slope.
- *Level-neutral return (P7-2).* Each ETF's return minus the average of the other four that day. On
  a day all Treasuries rally on payroll news that move cancels; what is left is the bucket against
  the rest of the curve, which a long-only book can hold as a rotation.
- *Driscoll-Kraay $t$.* The five ETFs share rate news on the same day, so they are not five
  independent draws. The standard error sums the five ETFs' errors on each date first and then
  treats the dates as the sample: 22,677 ETF-days count as 4,828 dates.
- *Power by permutation (`power_at_prior`).* Shuffle whole dates of real returns (the five ETFs
  stay together, so their correlation is kept, but the link to the auction calendar is broken), plant
  the prior effect of 0.04 sd a session, and see how often the read finds it: 95% of draws for P7-1,
  100% for P7-2. Without the plant the P7-1 $t$ exceeded 1.645 in 8% of draws (P7-2: 4.5%), so the
  P7-1 $t$ runs slightly wide; the real $t$ of 6.71 is far outside it.
- *BH-adjusted p.* The family `flow_positioning` now holds four screens and these three looks; the
  Benjamini-Hochberg adjustment scales each p-value by how many tests the family has run. P7-3's
  0.0050 becomes 0.0118.

## 3. Standard panels

- **P1 signal and input audit:** 1,734 coupon auctions 2002-07 to 2025-09 (no bills, FRNs or CMBs;
  offering above $100mn): no duplicate (date, CUSIP), no announcement after its auction, no
  non-positive offering; announced a median 4 business days ahead (5th percentile 2, maximum 6).
  ETF returns: no duplicated days, no stale runs (longest unchanged run 4 sessions, SHY). The score
  follows the calendar as it should: SHY's mean score is +0.51 in days 8–14 and +0.42 in days 22–31
  of the month (the 3-year and 2-year auctions), TLT's −0.37 in days 1–7 and +0.33 in days 15–21
  (the 30-year auction in the second week); its autocorrelation is about 0.6 to 0.7 at one session
  and negative at five (the cycle flips sign). The CMT yields are complete over the sample.
- **P4 events, regimes and change over time:** the owner's 20 event anchors each have 1 to 5
  auctions within seven days, so no event is free of auctions and none dominates. The share of
  score-nonzero sessions inside each regime is the regime's base rate to within 0.03 (for example
  `qe_expanding` 0.35 against 0.346, `high_vol` 0.14–0.18 against 0.177): the windows are not
  concentrated in any regime. Supply grew: 10-year-equivalent coupon supply into TLT's bucket went
  from $386bn (2009) to $1,467bn (2021); see `eda_assets/supply_by_year.png`. The dealer share fell
  every year after 2012 (`eda_assets/dealer_share.png`).
- **P8 redundancy:** each ETF's score against five calendar flags for the next session. The month-end
  window (last three, first two sessions) correlates 0.36 with SHY's score and 0.50 with IEI's, near
  zero for IEF (−0.09) and TLT (−0.01), 0.21 for TIP. Payroll days correlate −0.22 (SHY), −0.26
  (IEF), −0.23 (TLT): payroll Friday falls more often in the pre-auction window of the second-week
  auctions. FOMC and CPI correlations are under 0.18 in absolute value, Monday under 0.09. All five
  flags together explain 26% of IEI's score variance, 20% of SHY's, 10% of IEF's and 6% or less
  of TLT's and TIP's. These overlaps were found before the looks were read but after the plan; they
  are a design question for a spec, not a refutation.
- **P2:** each ETF on its CMT yield change, $R^2$ 0.81 (SHY), 0.91 (IEI), 0.92 (IEF), 0.88 (TLT),
  0.53 (TIP on `DGS10`). **P3, P5, P6:** not used (plan §3).
- **Hold rule (DX38), counts only:** 5 of the 5 ETFs trade without the 30-day hold.

## 4. Failure conditions

- *Funds buy more at auction, so dealers need less concession* (not measurable by a regime proxy;
  read from the lake's bidder data): the dealer share fell from a median 46% (2008–2014) to 21%
  (2015–2025), slope −2.8 points a year ($t$ −16.3). The timing read held in 2015–2021 (P7-3, $t$
  2.57) at about two thirds of the full-sample level-neutral slope (0.000126 against 0.000183), and
  the auction-day concession fell in all four tenors (2-year 1.10 → 0.16 bp; 30-year 1.67 →
  0.73 bp). The condition is under way, not complete; the 2022–2025 years are outside every look.
- *Fed purchases absorb supply* (`qe_expanding`): 41% to 45% of score-nonzero training sessions sit
  inside QE, so the full-sample read is not a QE-only effect, and not free of it either; how the
  effect differs inside QE was not looked at (it would be a fourth look).
- *Rate news swamps the concession* (`high_vol`): daily sd is 1.5 to 2.0 times higher inside
  `high_vol`, so the same concession is a smaller share of a day's noise there; 14% to 18% of
  window sessions are inside it.
- *Zero lower bound pins the front end* (`zero_rates`): SHY's daily sd is 6.6 bp inside against
  11.1 bp outside; 44% of SHY's auctions fall inside `zero_rates`. SHY's concession, in bp of price,
  is small in that half of the sample.
- *Dilution across the bucket* (not measurable from daily closes): the upper bound on how much of the
  auctioned maturity's yield move reaches each ETF is its $R^2$, 0.81 to 0.92 for the four nominal
  ETFs and 0.53 for TIP.

## 5. Spec choices

What the spec of 2026-12-07 took from this EDA:

- *Scope and horizon:* time series within each ETF, one-session horizon, daily rebalance, the score
  as defined in the plan (unchanged: it is what the looks read).
- *Universe:* IEI, IEF, TLT, TIP and SHY. SHY's switches (64 a year, 2-year and 3-year cycles
  overlapping) cost about 43 bp a year at 1 bp a side against a prior gain of 32 bp; for the other
  four the cost is 20 to 24 bp a year against 53 to 175 bp. A spec should state SHY's cost or drop
  SHY before it runs, and say which.
- *Controls:* the month-end window and payroll days (P8) as regressors next to the score, or the
  score read only on sessions outside them, decided in the spec before it runs. The level-neutral
  form already removes the part of the month-end move that all Treasuries share.
- *Horizon versus the owner's preference:* the trade turns over every few days (DX35 prefers weeks to
  months). The quick screen's machinery is built for a slower score; whether it takes a one-session
  score is the lead's question (pain point below).

## 6. Prior and power

The card's prior was a daily within-ETF IC of 0.03 (0.04 sd a session), from Lou, Yan & Zhang's
2-year figure (8.89 bp, $t$ 2.93; read through a search snippet, unverified) halved twice. The
looks read IC 0.049 (P7-1) and 0.037 (P7-2), a slope of about 0.08 sd a session: twice the prior and
close to the unhalved paper figure. The permutation check put detection at the prior at 0.95 (P7-1)
and 1.00 (P7-2), far above the `lead power` table's 0.325, because the table's planted score is slow
(half-life 63 sessions) and this one flips every few days. One-sign check: the score is −1, 0 or +1
and is read within each ETF, so drift cannot pass for timing. A spec's honest `n_trials` is 8: four
recorded `flow_positioning` screens, these three looks and the spec.

## 7. Predictive looks

Predictive looks: 3

All three read the training period only, to 2021-12-31 (DX52), through `run_look`, in family
`flow_positioning`, evidence `novel`, horizon 1 session, time series pooled within the five ETFs.

| look | question | sample | slope | Driscoll-Kraay $t$ | one-sided p | BH p | mean IC | ETF-days / dates | ledger row |
|---|---|---|---|---|---|---|---|---|---|
| P7-1 | cycle score → next-session vol-scaled return, within ETF | 2002-10 to 2021-12 | 0.000414 | 6.71 | 9.5e-12 | 4.7e-11 | 0.049 | 22,677 / 4,828 | 32 |
| P7-2 | the same on the level-neutral return | 2002-10 to 2021-12 | 0.000183 | 6.14 | 4.2e-10 | 1.3e-9 | 0.037 | 22,677 / 4,828 | 33 |
| P7-3 | P7-2 in 2015-01-02 to 2021-12-31 | 2015-01 to 2021-12 | 0.000126 | 2.57 | 0.0050 | 0.0118 | 0.030 | 8,810 / 1,762 | 34 |

*Post hoc notes (after the first data run, 2026-12-07; none changes a look's input).* (1) The first
run of `checks.py` read the macro calendar's event kind from a column that does not exist (it is the
partition folder), so P8's FOMC/CPI/payroll flags were all zero; fixed and P8 re-run. (2) Auctions
before the ETF era (before 2002-07) landed on the first session; the loader now starts at
2002-07-01. Those five sessions have no vol-scaled return (the first is 2002-10-29), so the three
looks read no score they touched. (3) The DX38 hold count read the registry's `available` property
as a method; fixed. (4) The observed effect is twice the prior, which says the prior's haircuts were
too deep, not that the test is wrong; no number in the plan changed.

## 8. Conclusion

Recommendation: spec
Reason: Every link held: dealers carry a median 23% to 39% of each bucket's auctions, every bucket has 8 to 24 auctions a year, auctions clear 0.7 to 1.1 bp above the previous day's market in three of four tenors, and the ETFs carry their maturity's yield ($R^2$ 0.81 to 0.92), and both training-period timing reads are strong ($t$ 6.71 within ETF, 6.14 level-neutral) and survive the non-dealer era at two thirds strength ($t$ 2.57), so the card has earned one pre-registered spec; that spec must fix in advance how it treats the month-end and payroll overlaps (P8) and SHY's costs, and the falling dealer share means the 2022–2025 holdout may read weaker than the training years.
Concluded: 2026-12-07
Lead decision: spec (lead, 2026-12-07)

The researcher writes the first three lines: exactly one recommendation (a spec as carded; the
card kept as a conditioner of a book; a narrower scope or universe; or close the card), one or
two sentences of reason, and the date. The research lead writes the decision at the next shift
(owner decision DX54), as `Lead decision: <one of the four> (lead, YYYY-MM-DD)`; a `close` or
`conditioner` decision goes in the daily digest, and the owner can overrule it.

Spec decision: no trial slot for `auction_cycle_ts_idea074` as written (lead, 2026-12-07, DX54; recorded by the researcher from the lead's G70 message). Its cost-aware pass probability is 0.01 at the screen's flat 5 bp one way (G65 `power_check.json`). The one variant above 0.20 (TLT alone without controls, 0.30) was simulated on the screen's open-to-open label, while the evidence sits on close-to-close vol-scaled returns, and a fourth look is not allowed. The spec stays on file and comes back first if the screen's cost model changes; the measured costs are G70 (`alpha_research/research/themes/event-flows/g70_costs/`). (Note, 2026-12-24: the pass chance is history, DX165. The spec was screened on real data at the measured costs on 2026-12-08 and failed; that result decides.)
