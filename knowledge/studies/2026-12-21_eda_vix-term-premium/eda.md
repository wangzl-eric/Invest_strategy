# EDA — IDEA-108 VIX-futures term premium against the same-beta ES hold

*2026-12-21 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed 9f000e0c, before any data) · owner page (Chinese): [2026-12-21_IDEA-108_做空VIX期货_数据探索.html](2026-12-21_IDEA-108_做空VIX期货_数据探索.html) · code: [vxdata.py](vxdata.py) (series), [checks.py](checks.py), [run_looks.py](run_looks.py), [run_panels.py](run_panels.py), [run_events.py](run_events.py) · saved: [eda_results.json](eda_results.json), [p7_looks.json](p7_looks.json), [data/](data/)*

*Run 2026-12-21 by researcher session rf-team-g160-bond-state (G227, the lead's go of 2026-12-21). Order: series code
written; descriptive checks run; the looks recorded once (ledger rows 83 and 84; P7-3 not run, plan §5); checks re-run on
the final series; panels, scope comparison and event study after the looks. No change to the plan after any data run.
Cboe's terms (docs/guides/local_file_ingest.md): nothing derived from Cboe data is committed as a series. Every number
here and on the owner page is a count, a share, a mean, a correlation or a date. The daily series and the event-study
pages stay in the git-ignored `data/signal_runs/_eda/IDEA-108/` and `data/event_studies/idea108/`.*

**Disclosed, post hoc (none changed the plan or a look):**
- The lake holds no 2012 VX contract, so the series starts on 2012-12-19 (the first session with a true front month) and
  the first month with a beta is 2013-07. Training months: **102** (2013-07 to 2021-12), not the plan's "about 110 from
  2012-11".
- A first sanity print of the built series showed the training mean of the daily residual before the look was recorded.
  P7-1 was then recorded once with the plan's own statistic; nothing was chosen after seeing it.
- `roll_down_by_tenor` was first coded on the raw step between buckets of unequal width (15 and 30 days) and read
  "refuted". The plan says the shape "in days to expiry", so the check was re-coded as the slope per day between the
  buckets' mean days to expiry, and reads "holds". Both versions are on record here; the bucket means did not change.
- A dry run of the looks paired 97 months, not 102: on the nine sessions without an ES return the trailing beta was
  blank and dropped five months. The beta now carries over those sessions (only that session's residual stays blank).
  Fixed before any look was recorded.

## 1. Economic logic

The card: hedgers (dealers' clients, asset managers, long-volatility ETPs) buy VIX futures for convexity and pay a
premium; leveraged funds and short-volatility products sell it. A short constant-30-day VIX futures position (CM30)
collects that premium. The card's yardstick: it must earn more than an ES position with the same market beta.

What the data say, link by link:

- **Who: holds.** In the CFTC financial report (VIX futures, code 1170E1), leveraged funds were net short in 93% of the
  522 training weeks; dealers plus asset managers net long in 92%. Mean net position as a share of open interest:
  dealers +11.4%, asset managers +8.9%, leveraged funds −19.6%. Dealers long and leveraged funds short in all 14 years.
- **Pressure: holds.** CM30 sat above the VIX on 84% of the 2,275 training sessions (second contract above the front on
  85%).
- **Trace: holds.** In contango the futures' premium over the VIX rises with days to expiry (4.6% at 0-15 days, 9.6% at
  15-30, 15.2% at 30-60, 20.3% at 60-90, 29.5% beyond), steepest at the short end: 0.34% a day, then 0.26%, 0.17%,
  0.09%.
- **Returns: refuted.** The unhedged short earned **+2.65% of notional a month** net of 1x costs over the 102 training
  months (t 1.28; +4.83% without the crash months 2018-02, 2020-02, 2020-03). After the same-beta ES hold the residual is
  **−1.72% a month** (t −1.27, P7-1) and still −0.68% without the crash months. The beta is about 4 (two-session, 4.11
  on average; 4.59 before 2020-10, 3.40 after): an ES position of four times the notional earned more than the short.
- **Corrected thesis.** The hedgers do pay, and the curve shows it, but what they pay is the price of equity risk, not
  something on top of it. In this sample the short sold convexity for less than an equal-beta ES position earned. The
  sign is the same as IDEA-079's short ES straddle (all beta) and points the other way for the buyer: long VIX futures
  were a cheaper way to carry negative equity beta than selling ES (section 9).

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `crash_size` was refuted because the loss did pass the line: this failure is in the data.*

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. By the own day the gap between the two groups of months is wider, with the same sign. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** crash_size (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_positions` | who | Hedgers hold the long side, speculators the short (CFTC TFF, VIX futures) | leveraged funds net long in more than half the weeks of 2012-2021 | holds — leveraged funds net long in 7% of training weeks; dealers+asset managers net long in 92%; dealers long and leveraged funds short in 14 of 14 years | weeks 718, weeks_train 522, share_weeks_net_long_train {'dealer': 0.8467432950191571, 'asset_mgr': 0.9233716475095786, 'lev_money': 0.07088122605363985}, share_weeks_dealer_plus_am_net_long_train 0.923, mean_net_share_of_oi_train {'dealer': 0.1142977908402609, 'asset_mgr': 0.08879058727623503, 'lev_money': -0.19577903115021597}, share_weeks_net_long_by_year {'dealer': {2012: 1.0, 2013: 1.0, 2014: 0.788, 2015: 0.538, 2016: 0.788, 2017: 1.0, 2018: 0.528, 2019: 0.923, 2020: 0.904, 2021: 1.0, 2022: 1.0, 2023: 1.0, 2024: 0.962, 2025: 0.821}, 'asset_mgr': {2012: 1.0, 2013: 1.0, 2014: 0.904, 2015: 0.846, 2016: 0.981, 2017: 0.827, 2018: 0.925, 2019: 0.885, 2020: 0.923, 2021: 0.942, 2022: 0.981, 2023: 0.827, 2024: 0.226, 2025: 0.923}, 'lev_money': {2012: 0.0, 2013: 0.0, 2014: 0.154, 2015: 0.327, 2016: 0.135, 2017: 0.0, 2018: 0.094, 2019: 0.0, 2020: 0.0, 2021: 0.0, 2022: 0.0, 2023: 0.0, 2024: 0.189, 2025: 0.026}}, years_dealer_long_and_lev_short 14, years 14 |
| `contango_share` | pressure | Futures sit above the VIX most of the time | b_t > 0 in under 55% of training sessions | holds — CM30 above the VIX on 84% of training sessions | share_basis_positive_train 0.839, share_f2_above_f1_train 0.853, sessions_train 2275, share_basis_positive_by_year {2012: 0.5, 2013: 0.925, 2014: 0.861, 2015: 0.782, 2016: 0.881, 2017: 0.952, 2018: 0.61, 2019: 0.889, 2020: 0.731, 2021: 0.933, 2022: 0.737, 2023: 0.948, 2024: 0.774, 2025: 0.694}, share_f2_above_f1_by_year {2012: 0.875, 2013: 0.96, 2014: 0.893, 2015: 0.79, 2016: 0.857, 2017: 0.944, 2018: 0.637, 2019: 0.897, 2020: 0.704, 2021: 0.992, 2022: 0.753, 2023: 0.988, 2024: 0.81, 2025: 0.774}, mean_basis_train 0.0909, median_basis_train 0.105 |
| `roll_down_by_tenor` | trace | The curve is steepest at the short end, where the premium is collected | flat or convex at the short end in contango | holds — rising and concave in days to expiry, steepest at the short end; slope per day of F/VIX-1, contango: 0.34%, 0.26%, 0.17%, 0.09% | contango {'mean': {'0-15': 0.0456, '15-30': 0.0956, '30-60': 0.152, '60-90': 0.2029, '90+': 0.295}, 'mean_days': {'0-15': 7.8, '15-30': 22.6, '30-60': 44.7, '60-90': 74.1, '90+': 180.1}, 'n': {'0-15': 1255, '15-30': 1320, '30-60': 2536, '60-90': 2572, '90+': 15899}}, backwardation {'mean': {'0-15': -0.0401, '15-30': -0.0608, '30-60': -0.079, '60-90': -0.0868, '90+': -0.0848}, 'mean_days': {'0-15': 7.6, '15-30': 21.9, '30-60': 44.5, '60-90': 74.0, '90+': 180.1}, 'n': {'0-15': 241, '15-30': 288, '30-60': 542, '60-90': 542, '90+': 3343}}, slope_per_day_contango [0.00338, 0.00255, 0.00173, 0.00087], steps_contango [0.05, 0.0564, 0.0509, 0.0921] |
| `beta_and_convexity` | returns | The hedge removes the linear part; what is left is short convexity | descriptive, no refutation: it sizes the residual's crash leg | holds — on the worst 5% of ES days the short loses -11.14% against -10.72% from beta | mean_beta_same_day 4.13, mean_beta_two_session 4.11, beta_by_era {'beta1': {'from_2020_10': 3.37, 'to_2020_09': 4.657}, 'beta2': {'from_2020_10': 3.4, 'to_2020_09': 4.595}}, beta_by_year {'beta1': {2013: 4.915, 2014: 4.213, 2015: 4.493, 2016: 4.567, 2017: 5.527, 2018: 6.968, 2019: 3.417, 2020: 2.677, 2021: 3.514, 2022: 3.628, 2023: 2.195, 2024: 3.709, 2025: 4.341}, 'beta2': {2013: 4.599, 2014: 4.195, 2015: 4.317, 2016: 4.356, 2017: 5.698, 2018: 6.838, 2019: 3.362, 2020: 2.838, 2021: 3.404, 2022: 3.543, 2023: 2.213, 2024: 3.938, 2025: 4.436}}, worst5pct_es_days 154, worst5pct_mean_short_pct -11.1, worst5pct_mean_beta_times_es_pct -10.7, worst5pct_mean_alpha_pct -0.427, tail_beta_worst5pct 3.83 |
| `crash_size` | failure:vol_spike | The failure case, sized at the weight fixed in the plan (w* = 0.10) | E1's or E2's unhedged loss at w* is more than 10% of the book (not survivable) | **refuted** — at w*=0.10: E1 trough -11.2%, E2 trough -15.9% of the book; sleeve -1.27% a year | w_star 0.1, carry_month_net1 0.0265, E1 {'unhedged': {'end_pct': -9.22640982191515, 'trough_pct': -11.153636447872906, 'worst_session_pct': -9.97274087169613, 'worst_session': '2018-02-05', 'months_of_carry': 42.11703497939992}, 'hedged': {'end_pct': -5.058340298740982, 'trough_pct': -7.349825345143501, 'worst_session_pct': -6.960531971826462, 'worst_session': '2018-02-05'}, 'svxy': {'end_pct': -12.885525816356624, 'trough_pct': -14.034130110505927, 'worst_session_pct': -8.29573937299804, 'worst_session': '2018-02-06'}, 'sessions': 7}, E2 {'unhedged': {'end_pct': -11.619087182146327, 'trough_pct': -15.863547115763332, 'worst_session_pct': -3.4907044203650086, 'worst_session': '2020-03-16', 'months_of_carry': 59.902039294043895}, 'hedged': {'end_pct': -4.45147996701265, 'trough_pct': -4.878918681621435, 'worst_session_pct': -2.731793460222161, 'worst_session': '2020-03-13'}, 'svxy': {'end_pct': -11.297355511502992, 'trough_pct': -15.542084593806004, 'worst_session_pct': -3.90536028008663, 'worst_session': '2020-03-16'}, 'sessions': 48}, E3 {'unhedged': {'end_pct': -5.864776933417682, 'trough_pct': -5.864776933417682, 'worst_session_pct': -2.571291547020186, 'worst_session': '2015-08-24', 'months_of_carry': 22.145872909300056}, 'hedged': {'end_pct': -3.3125096297084933, 'trough_pct': -3.3125096297084933, 'worst_session_pct': -1.3597778596816676, 'worst_session': '2015-08-27'}, 'svxy': {'end_pct': -5.743420579401892, 'trough_pct': -5.743420579401892, 'worst_session_pct': -1.882369671102533, 'worst_session': '2015-08-24'}, 'sessions': 10}, E4 {'unhedged': {'end_pct': -3.285209314037696, 'trough_pct': -7.51786111670082, 'worst_session_pct': -4.3517778705848675, 'worst_session': '2024-08-05', 'months_of_carry': 28.38805273079732}, 'hedged': {'end_pct': -2.353458047281054, 'trough_pct': -5.404635652369194, 'worst_session_pct': -3.27523302105666, 'worst_session': '2024-08-05'}, 'svxy': {'end_pct': -3.1441116144855674, 'trough_pct': -7.369991240741413, 'worst_session_pct': -4.286857908940605, 'worst_session': '2024-08-05'}, 'sessions': 7}, E1_day {'unhedged_pct': -9.97274087169613, 'hedged_pct': -6.960531971826462, 'hedged_two_session_pct': -7.438401893509915, 'cm30_rise_pct': 99.63096183491383}, max_one_session_cm30_rise_pct 99.6, max_one_session_cm30_rise_day 2018-02-05, not_survivable True, surviving_weight_post_hoc 0.0612, alpha_month_net1 -0.0172, sleeve_return_pct_year -1.27, not_worth_a_sleeve True |
| `premium_in_high_vol` | failure:high_vol | The residual premium is smaller or negative in months starting with the VIX above 25 | it is a failure condition: the check sizes it; it refutes nothing | undecided — mean monthly residual 0.27% in high-vol months vs -0.96% otherwise | mean_alpha_month_net1_pct {'0.0': -0.9606831317620343, '1.0': 0.2704748193168952}, months {'0.0': 127, '1.0': 20} |
| `calm_before_shock` | failure:low_vol | The large losses start from a calm, crowded state (VIX below 15 in the 21 sessions before) | fewer than half of the episodes start from low_vol | holds — 16 of 25 shocks had the VIX below 15 in the 21 sessions before | events {'E1': '2018-02-01', 'E2': '2020-02-24', 'E3': '2015-08-18', 'E4': '2024-08-01', 'loss_2012-12-28': '2012-12-28', 'loss_2013-02-25': '2013-02-25', 'loss_2013-04-15': '2013-04-15', 'loss_2015-06-29': '2015-06-29', 'loss_2015-12-11': '2015-12-11', 'loss_2016-06-13': '2016-06-13', 'loss_2016-09-09': '2016-09-09', 'loss_2017-05-17': '2017-05-17', 'loss_2017-08-10': '2017-08-10', 'loss_2018-10-10': '2018-10-10', 'loss_2019-05-13': '2019-05-13', 'loss_2019-08-05': '2019-08-05', 'loss_2020-03-27': '2020-03-27', 'loss_2020-06-11': '2020-06-11', 'loss_2021-01-27': '2021-01-27', 'loss_2021-05-12': '2021-05-12', 'loss_2021-07-19': '2021-07-19', 'loss_2021-11-26': '2021-11-26', 'loss_2022-05-05': '2022-05-05', 'loss_2024-09-03': '2024-09-03', 'loss_2025-04-03': '2025-04-03'}, calm_in_21_before {'E1': True, 'E2': True, 'E3': True, 'E4': True, 'loss_2012-12-28': False, 'loss_2013-02-25': True, 'loss_2013-04-15': True, 'loss_2015-06-29': True, 'loss_2015-12-11': True, 'loss_2016-06-13': True, 'loss_2016-09-09': True, 'loss_2017-05-17': True, 'loss_2017-08-10': True, 'loss_2018-10-10': True, 'loss_2019-05-13': True, 'loss_2019-08-05': True, 'loss_2020-03-27': False, 'loss_2020-06-11': False, 'loss_2021-01-27': False, 'loss_2021-05-12': False, 'loss_2021-07-19': False, 'loss_2021-11-26': False, 'loss_2022-05-05': False, 'loss_2024-09-03': True, 'loss_2025-04-03': False}, share_from_low_vol 0.64, loss_sessions_beyond_15pct ['2012-12-28', '2013-02-25', '2013-04-15', '2015-06-29', '2015-08-24', '2015-12-11', '2016-06-13', '2016-06-24', '2016-09-09', '2017-05-17', '2017-08-10', '2018-02-05', '2018-10-10', '2019-05-13', '2019-08-05', '2020-02-24', '2020-02-27', '2020-03-09', '2020-03-12', '2020-03-16', '2020-03-27', '2020-06-11', '2021-01-27', '2021-02-25', '2021-05-12', '2021-07-19', '2021-11-26', '2022-05-05', '2024-08-02', '2024-08-05', '2024-09-03', '2025-04-03', '2025-04-04', '2025-04-10'], fwd21_alpha_net1_pct_after_low_vol_month_end -2.53, fwd21_alpha_net1_pct_other_month_ends -0.197, month_ends {'low_vol': 58, 'other': 82} |
| `hedge_in_drawdowns` | failure:equity_drawdown | In equity drawdowns the ES hedge covers the beta part of the loss; the residual still loses | sizes the residual; no refutation | undecided — in drawdown sessions: short -260%, residual 42% (summed) | sessions 352, sum_short_net1_pct -260, sum_alpha_net1_pct 42.1, hedge_pnl_pct 302, share_of_loss_offset 1.16, outside {'sessions': 2725, 'sum_short_net1_pct': 685.6249956157505, 'sum_alpha_net1_pct': -158.70802385746904} |
| `open_interest_around_shocks` | failure:not measurable (the ETP roll's size against open interest) | Open interest rises into the calm before a shock and falls after it | descriptive; it only shows what can be seen of the unmeasurable condition | undecided — open interest rose into 1 of 3 shocks and fell after 3 | E1 {'rise_into_pct': -1.1152631546220482, 'change_after_pct': -33.566352082516374}, E2 {'rise_into_pct': 5.300524101792248, 'change_after_pct': -34.954719120028955}, E3 {'rise_into_pct': -1.9446841242885426, 'change_after_pct': -8.031634618169504} |
| `payers_leave` | failure:post_2021 | The payers left after 2018 and 2021: open interest and contango lower | descriptive | holds — open interest and contango by era (2013-17, 2018-21, 2022-25) | by_era {'contango': {'2013-2017': 0.8801, '2018-2021': 0.7907, '2022-2025': 0.7945}, 'mean_basis': {'2013-2017': 0.1069, '2018-2021': 0.0715, '2022-2025': 0.0626}, 'cftc_oi': {'2013-2017': 424087.9192, '2018-2021': 378569.813, '2022-2025': 358515.1951}}, cftc_oi_by_year {2013: 394646.42307692306, 2014: 390208.0961538461, 2015: 332993.01923076925, 2016: 412979.42307692306, 2017: 589612.6346153846, 2018: 461615.88679245283, 2019: 410853.3076923077, 2020: 302831.78846153844, 2021: 338978.26923076925, 2022: 309433.98076923075, 2023: 375824.71153846156, 2024: 376144.75471698114, 2025: 372657.3333333333}, contango_by_year {2013: 0.925, 2014: 0.861, 2015: 0.782, 2016: 0.881, 2017: 0.952, 2018: 0.61, 2019: 0.889, 2020: 0.731, 2021: 0.933, 2022: 0.737, 2023: 0.948, 2024: 0.774, 2025: 0.694} |
<!-- eda-checks:end -->

## 3. Standard panels

- **P1 signal and input audit** (`data/panels.json`, P1):
  - Weeklies told apart by `duration_type`: 29,474 monthly and 12,925 weekly rows; only monthly kept.
  - First session 2012-12-19 (no 2012 contract in the lake); 3,214 sessions to 2025-09-30.
  - Sessions without a short return: 1 (the first). The January 2014 gap (VX-KI-1) lies in contracts the CM30 did not
    hold on those days.
  - Days to expiry: front 1-36, second 28-64; mean front weight 0.53.
  - Nine sessions without an ES return (the chain's gaps: 2014-06-12, 2014-09-23 to 25, 2015-09-25, 2018-08-17,
    2021-09-17, 2023-09-15, 2025-09-19): no residual on those days, nothing filled. Eight ES sessions on days the CFE was
    closed were compounded into the next CFE session.
  - ES roll rule: the continuous module's (to the next quarterly contract when its open interest exceeds the held one's;
    never on the last trading session); 58 rolls, all on open interest.
  - VIX and SVXY: no missing session. SVXY −1x to 2018-02-27, −0.5x after.
  - CFTC: code 1170E1 is in the lake's financial file, 718 weeks 2012-01 to 2025-09.
- **P2 linear relation:** beta same-day 4.13 against two-session 4.11 on average; before 2020-10 4.66 and 4.59, after
  3.37 and 3.40. The 15-minute settle gap (VX-KI-3) did not bias the same-day beta down in this sample. By year the
  two-session beta ran from 2.2 (2023) to 6.8 (2018).
- **P3 tails (the core):**
  - Daily skew of the short −4.47 (kurtosis 71); of the residual −4.27.
  - The 10 worst sessions (2018-02-05, 2020-06-11, 2020-03-16, 2016-06-24, 2021-11-26, 2015-08-24, 2021-01-27,
    2017-08-10, 2020-03-09, 2013-04-15) average −35% of notional. Together they equal the whole training sum of the
    short (ratio −1.01).
  - Correlation with ES 0.74 overall; 0.55 on ES's worst 10% of days, 0.14 on its best 10%.
  - On ES's worst 5% of days (154) the short lost 11.14% against 10.72% from beta: a residual of −0.43%. The tail beta
    there is 3.83, below the average: the convexity leg is small next to the linear one.
- **P4 events, regimes and change over time:**
  - Sessions per state to 2025-09: `vol_spike` 258, `high_vol` 375, `low_vol` 1,399, `equity_drawdown` 352,
    `post_2021` 1,191.
  - 31 inversions of five sessions or more (longest: 2020-02-21 to 04-23, 44 sessions; 2015-08-20 to 10-02, 31).
  - By year (mean monthly residual, net 1x): negative in 2013, 2014, 2018, 2020; positive in 2016, 2021, and large in
    2022 (+7.05%) and 2023 (+6.01%), exploratory years after training. 2022 was an equity fall without a VIX spike, so the
    short ES hedge earned. 2024 −5.96% (August).
  - Episodes: §4 below and section 9.
- **P6 futures curve:** mean premium over the VIX, F1 5.1%, F2 11.5%, F3 15.6%, F4 18.4%; share of sessions above the
  VIX 79%, 84%, 84%, 85%. Roll-down by tenor in `roll_down_by_tenor`.
- **P8 redundancy** (102 training months): the residual's correlation with:
  - the ES monthly excess return: 0.06 (near zero by construction);
  - the Ken French market factor: −0.06;
  - IDEA-079's short ES straddle (net 1x): 0.48;
  - SVXY's residual: 0.91.

  The unhedged short's correlation with ES is 0.78.

## 4. Failure conditions

| condition | proxy | what the data show |
|---|---|---|
| shocks: the CM30 doubles | `vol_spike` | `crash_size`: at the fixed stress weight 0.10, 2018-02-05 cost 9.97% of the book in one session (CM30 +99.6%, the largest one-session rise in the sample), the E1 window's trough −11.2%, E2 (2020-02-24 to 04-30) −15.9%. **Not survivable at $w^*$**: both cross the 10% line. The weight at which the worse of the two costs 10% is 0.061 (post hoc) |
| high volatility | `high_vol` | the residual was **not** smaller in months starting with the VIX above 25: +0.27% (20 months) against −0.96% (127). Cheng's state effect does not appear in the residual |
| calm, crowded carry | `low_vol` | 16 of 25 shocks had the VIX below 15 in the 21 sessions before (E1-E4 all). After a month-end in `low_vol` the next 21 sessions' residual averaged −2.53% against −0.20% |
| equity drawdowns | `equity_drawdown` | in the 352 drawdown sessions the short lost 260% (summed, % of notional); the hedge earned 302%, more than the loss, and the residual **gained** 42%. The residual lost outside drawdowns: −159% over 2,725 sessions. The hedge over-covers in falls and costs in calm rises |
| the ETP roll's size against open interest | not measurable | open interest did not rise into the shocks (−1.1%, +5.3%, −1.9% for E1, E2, E3 against the quarter before) and fell after all three (−34%, −35%, −8%) |
| the payers left | `post_2021` | CFTC open interest: 424k contracts (2013-17), 379k (2018-21), 359k (2022-25); contango share 88%, 79%, 79%; mean basis 10.7%, 7.2%, 6.3% |

## 5. Spec choices

None: the recommendation is close (section 8). The scope comparison in section 9 shows every neighbouring choice the
plan fixed (beta window 126 or 504 sessions, same-day beta, 60- or 90-day tenor, SVXY); none turns the residual
positive.

## 6. Economic case

Who, pressure and trace held: hedgers are long, leveraged funds short, the 30-day future is above the VIX 84% of the time and the
curve is steepest at the front. Returns did not: what the short earns is less than an ES position with the same beta earns, in
both halves of the training period (−0.77% and −2.39% a month) and outside the crash months (−0.68%). An informed
sceptic would say the "VIX roll premium" is the equity premium seen through a beta of four, and the data agree. The
sign the thesis predicts, a positive residual, is the opposite of what was found.

## 7. Predictive looks

Predictive looks: 2

| look | question | statistic (training, net 1x) | ledger |
|---|---|---|---|
| P7-1 | always-on short CM30, residual after the same-beta ES hold | mean −1.72% a month, NW t −1.27, 102 months, p 0.90, BH 0.93 (family `carry`) | row 83 |
| P7-2 | month-end basis predicts next month's residual | slope +0.198, NW t 1.08, 102 months, p 0.14, BH 0.46 | row 84 |
| P7-3 | timed against always-on at equal exposure | **not run**: P7-1's mean is not positive (plan §5); unspent, not counted | — |

Detail (`data/p7_detail.json`, shown, not judged):
- P7-1 gross −1.32% (t −0.97), net 2x −2.13%; halves −0.77% (to 2016-12) and −2.39% (from 2017-01); without the crash
  months −0.68%.
- P7-2's slope comes from the crash months: without them it is −0.061 (t −0.44); first half −0.066, second half +0.285.
  By basis quintile the next month's residual is negative in all five (−2.41%, −3.64%, −0.16%, −1.95%, −0.50%).
- SVXY beside it: +1.94% a month unhedged, residual −0.98% (t −0.71) before the hedge's ES costs, −1.01% after them
  (section 9).

Clock: each look reads months that ended by 2021-12-31 (DX52).

## 8. Conclusion

Recommendation: close
Reason: The payer and the curve hold (hedgers long in 92% of weeks, the 30-day future above the VIX on 84% of sessions), but the short's return is equity beta: after the same-beta ES hold the residual is −1.72% a month (t −1.27) and negative under every hedge window, tenor and SVXY. At the plan's stress weight 2018-02-05 and 2020-03 each cost more than 10% of the book, and at the weight that survives the sleeve would lose 1.27% a year.
Concluded: 2026-12-21
Lead decision: close (lead, 2026-12-21). Checked by an independent recomputation from the lake (own CM30 and ES front-by-open-interest series, 252-session two-session beta): unhedged short +3.18% a month (t 1.60), residual −1.29% a month (NW t −0.94), 102 months, 2018-02-05 CM30 +99.6%; the same sign and the same verdict as P7-1. The derived card of section 9 (long VX as an equity-beta reducer) is not carded now: the residual's mirror is not significant (t 1.27) and 2022–23 point the other way; it goes to the base book's tail-hedge design list (DX105) beside the other hedge candidates.

Plan §6 close triggers met: P7-1's mean ≤ 0; §4 "not worth a sleeve" (and "not survivable at $w^*$").
`contango_share` held, so the close is about returns, not the curve.

## 9. Failure review

### Where it failed

The **returns** link. P7-1's residual after the same-beta ES hold was −1.72% of notional a month (NW t −1.27, 102
training months), held against the plan's spec line of a positive mean with t ≥ 2.0. The §4 lines failed as well:
- at $w^* = 0.10$ the E1 trough cost 11.2% and the E2 trough 15.9% of the book, against the 10% line;
- at the surviving weight 0.061, $12 \times (-1.72\%) \times 0.061 = -1.27\%$ of the book a year, against the 0.5% line.

The one that decided the result is the residual: with a negative residual no weight is worth holding.

### Why, in the data

Case by case, the worst stretches of the 10% sleeve (event study, `data/events.json`; pages in the git-ignored
`data/event_studies/idea108/`):

| stretch | peak → trough | depth (book) | VIX at the peak → high | what happened |
|---|---|---|---|---|
| 1 | 2018-01-11 → 2020-03-18 (regained 2023-01-10) | −18.6% | 9.9 → 82.7 | First leg, 5 Feb 2018: CM30 +99.6% in one session, the sleeve −10% of the book. Credit barely moved (Baa spread 1.56 to 1.69), the dollar little: a volatility-product event. The sleeve had not recovered when March 2020 took it to its low. In 10 Feb to 1 Apr 2020 the sleeve fell 14% while SPY fell 26% and the 60/40 14%, with credit spreads from 2.0 to 4.3 and claims to 6 million: a broad crash |
| 2 | 2024-07-12 → 2025-04-08 | −11.2% | 12.5 → 52.3 | August 2024 (the yen carry unwind) then April 2025 (tariffs); worst session 2025-04-03 |
| 3 | 2015-08-10 → 2016-02-11 | −9.1% | 12.2 → 40.7 | 24 August 2015, then January–February 2016 |

All three started with the VIX below 15 in the 21 sessions before (`calm_before_shock`).

What tells the good months from the bad is the hedge, not the shocks:
- In the 352 equity-drawdown sessions the ES hedge earned more than the short lost, so the residual **gained** 42%
  (summed).
- In the 2,725 other sessions the residual **lost** 159%. Why is not settled. *(Corrected 2026-12-23: the first version
  said that the beta of about 4 is set by the big down days. Section 3 shows the opposite, the tail beta is below the
  average, so that explanation was a guess the study's own numbers do not support.)*
- Shocks: only 3 of the 102 training months (2018-02, 2020-02, 2020-03) are crash months. Without them the residual is
  still −0.68% a month.

### Scope comparison

The same 102 training months and 1x costs, residual after the hedge of each row (post hoc, descriptive, train sandbox
DX136; adds no look, decides nothing; `data/panels.json` "scope"):

| choice | alternative | mean residual / month | NW t | without crash months | worst month | mean beta |
|---|---|---|---|---|---|---|
| hedge window | **252 sessions, two-session (the plan)** | **−1.72%** | −1.27 | −0.68% | −73.1% | 4.39 |
| hedge window | 126 sessions | −2.39% | −1.74 | −1.37% | −74.4% | 4.54 |
| hedge window | 504 sessions | −1.76% | −1.24 | −0.49% | −67.4% | 4.27 |
| beta horizon | same-day beta, 252 | −1.86% | −1.32 | −0.64% | −78.4% | 4.45 |
| hedge | none (beta 0) | +2.65% | 1.28 | +4.83% | −91.5% | 0 |
| tenor | 60-day constant maturity | −1.84% | −1.71 | −0.88% | −53.1% | 3.17 |
| tenor | 90-day constant maturity | −1.75% | −1.96 | −0.98% | −51.5% | 2.46 |
| instrument | SVXY (gross) | −1.01% | −0.72 | +0.15% | −100.6% | 3.14 |

Every hedged row is negative. Longer tenors lose less in the worst month (−51% to −53% against −73%) but carry the same
negative residual, with smaller betas. The only positive row is the unhedged short, whose return is the equity beta.

### What to add

1. **Long VIX futures as the cheaper way to cut equity beta** (role `risk`, family `defensive_vol`, a new card, derived
   after results).
   - Mechanism: the residual's sign says that, at equal beta, holding long CM30 cost less than selling ES. The buyer of
     convexity paid less than the beta-equivalent equity premium, and got the crash leg as well.
   - What it changes: a book that must reduce equity beta in some state uses long VIX futures in place of fewer ES or
     SPY.
   - Who pays: the short-volatility sellers (leveraged funds), who accept less than the equity premium for selling
     convexity.
   - Data: in the lake (VX, ES, CFTC).
   - Caveats: the evidence is the same t −1.27 seen from the other side, so it is weak. 2022–2023 (+7% and +6% a month
     of residual, exploratory years) went the other way. It must be tested on its own windows and episodes, not on these
     102 months again.
2. **Short volatility only when the hedgers' pressure is extreme** (role `conditioner`).
   - Mechanism: dealers plus asset managers' net long as a share of open interest, in its top quintile, as the state in
     which hedgers overpay.
   - Who pays: the same hedgers.
   - Data: CFTC weekly, in the lake.
   - Prior: low, because the basis, the price of that pressure, did not time the residual (P7-2's slope vanishes
     without the crash months).
3. **None for the always-on short.** Every neighbouring hedge window, tenor and the ETF form give a negative residual, so
   no parameter choice is left to try.
