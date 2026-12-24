# EDA — IDEA-111 One credit-cycle rule: spread level, run trace and safe rungs

*2026-12-22 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (lake only) · plan: [eda_plan.md](eda_plan.md) (committed 2026-12-21 before any data; BAA10Y-from-1993 amendment committed 2026-12-22 before any read) · owner page: [2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html](2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html) · code: `state.py`, `checks.py`, `p7_looks.py`, `build_page.py`*

*Data: BAA10Y from 1993-01 (lead decision 2026-12-22, RES-001); DTB3, VIXCLS, VXVCLS (VIX3M, declared before any read, for the P8 panel) from 2001; LQD, HYG, IEF, SPY from 2002-07; the rungs VCSH, IGSB, HYBB signed off WARN by the owner 2026-12-22 and read as monthly returns. Part B (run trace) not run: ICI weekly flows and iShares daily NAV are not in the lake.*

**Correction, 2026-12-23 (G280, page and record audit).** Two rows were wrong and their verdicts change; no look was
re-run and the lead's decision stands. (1) `failure_treasuries_sold` read the VIX a day late, so it described the day
after a jump. On the day of the jump itself IEF rose on 59.8% of 386 days, against 51.0% of other days (mean +12.8 bp
against 0.0), and on 79.8% of the 104 first days of a jump (+38 bp). By the plan's own rule the failure condition is
refuted: Treasuries did shelter on spike days. That holds to 2021-12 (61.8%, +16.1 bp) and not in 2022-01 to 2025-09
(50.7% against 48.1%, -2.7 bp); in the cash rush of 2020-03-09 to 18 IEF lost 3.8%. (2) `tight_spreads_widen`: with
lags counted in calendar months the t of the 24-month widening is 1.67 (its 38 months fall in two clusters nine years
apart), not 2.37, so the row is undecided. The lines
below are corrected where they stand.

## 1. Economic logic

The spread is mostly a premium that is larger after it widens, paid by holders forced to sell (run-prone bond funds,
capital-constrained insurers and banks, dealers short of balance sheet); at tight spreads constrained buyers overpay.
The data point the way of the **time-varying premium**, but weakly and through few months: the spread's 10-year
percentile has a positive slope on next-quarter duration-hedged credit returns in the training years (t 1.64 for LQD,
1.15 for HYG at the right Newey-West lag), carried mostly by the rebound months 2009-01 to 06 and 2020-03, and it
survives holding the same quarter's SPY fixed; tight spreads are followed by widening on average, but not reliably (t 1.67
with calendar lags; first written as 2.37). They do not support the **safe-rung tilt** (the short and BB rungs do not pay relatively more at tight spreads), and the **run** half (outflows and
discounts as a trace, and stepping out while it is on) is untested for lack of data. One correction to the chain: a wide
spread is not the end of the selling. In 2008 it was already wide (percentile 0.87 to 0.93) for three months before
the worst quarter.

## 2. Implications: results

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** safe_rungs_at_tight (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** failure_treasuries_sold (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `spread_state_audit` | who | BAA10Y's 10-year percentile is defined month by month without look-ahead | a month-end value revised after the fact, or gaps longer than five sessions | holds — BAA10Y read point in time (value known at each business month-end, the lake's publication lag); first state 1998-01, one month after the plan's 1997-12, because the 60 month-ends are the previous ones | first_value 1993-01, first_state 1998-01, months 393, missing_month_ends 0, share_wide 0.232, share_tight 0.211, level_min 1.28, level_max 6.06, level_max_month 2008-11, beta_IEF {'LQD': 0.66, 'HYG': -0.183}, beta_IEF_t {'LQD': 7.73, 'HYG': -1.07} |
| `wide_after_selloffs` | pressure | wide spreads follow selling (a 5% three-month hedged-credit loss), not calm repricing | fewer than half of wide months follow such a loss | undecided — loss: hedged LQD or HYG down 5% or more over three months; 'after': same month or the 12 before | wide_months 47, share_after_loss 0.617, loss_months ['2007-07', '2008-09', '2008-10', '2008-11', '2009-03', '2011-09', '2016-01', '2020-03', '2022-03', '2022-04', '2022-05', '2022-06', '2022-08', '2022-10', '2023-10'], wide_without_loss ['2002-08', '2002-09', '2002-10', '2002-11', '2002-12', '2003-01', '2003-02', '2003-03', '2003-04', '2003-05', '2003-06', '2008-08', '2010-10', '2011-08', '2015-09', '2015-10', '2015-11', '2015-12'] |
| `run_trace_flows` | trace | weekly bond-fund outflows below -2 sd mark the named runs | blocked: ICI flows not in the lake | undecided — not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes) |  |
| `run_trace_discount` | trace | LQD's discount to NAV marks the same runs; HYG's may not | LQD never below -2% outside 2020; blocked: no NAV in the lake | undecided — not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes) |  |
| `wide_spreads_pay` | returns | hedged credit earns more in the quarter after wide spreads (P7-1, P7-2) | slope <= 0 for both LQD and HYG | holds — looks P7-1/P7-2 as recorded; the next-quarter hedged return by fifth and the slope without Lehman are a description of the looks, training months only, not counted | looks {'P7-1': {'slope': 0.0222, 't': 3.094, 'p_value': 0.001, 'bh_adjusted_p': 0.0069, 'n': 230.0}, 'P7-2': {'slope': 0.0292, 't': 1.8978, 'p_value': 0.0289, 'bh_adjusted_p': 0.0462, 'n': 173.0}}, LQD {'wide': {'mean_next_quarter': 0.0174, 't': 1.6121, 'n': 47}, 'middle': {'mean_next_quarter': 0.0041, 't': 2.0998, 'n': 135}, 'tight': {'mean_next_quarter': -0.0004, 't': -0.1122, 'n': 48}, 'slope_without_2008-07_to_2009-03': 0.0244, 'slope_all_monthly': 0.0232}, HYG {'wide': {'mean_next_quarter': 0.0235, 't': 1.0342, 'n': 36}, 'middle': {'mean_next_quarter': 0.0178, 't': 4.5406, 'n': 96}, 'tight': {'mean_next_quarter': 0.0021, 't': 0.4616, 'n': 41}, 'slope_without_2008-07_to_2009-03': 0.0373, 'slope_all_monthly': 0.0295} |
| `run_exit_then_reentry` | returns | stepping out while the trace is on avoids the loss and the re-entry catches most of the rebound (P7-3) | hedged return while the trace is on >= 0, or re-entry after most of the rebound; blocked | undecided — not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes); P7-3 not run and not counted |  |
| `tight_spreads_widen` | returns | tight spreads are followed by widening over 24 months (1998 to 2021-12) | narrowing or no change after tight months | undecided — BAA10Y change from month t to t+24, t from 1998-01 to 2019-12 (ends by 2021-12); NW lag 24 calendar months (corrected 2026-12-23: the lag of 24 rows first used, t 2.37, ignores the gaps between tight months) | tight_mean_change_pp 0.911, tight_t_nw24 2.37, tight_t_calendar24 1.67, tight_n 38, all_mean_change_pp 0.021, all_n 264, tight_share_widened 0.789, tight_months_first_last ['2005-02', '2019-12'], last_start_month 2019-12 |
| `safe_rungs_at_tight` | returns | at tight spreads the short and BB rungs pay more per unit of risk than LQD and HYG | the safe rungs no better in tight months than in others | **refuted** — annualised excess return over volatility, same-month returns grouped by the month-end state (contemporaneous, not a forecast), each pair from its first common full month to 2025-09 | VCSH_vs_LQD {'first': '2009-12', 'tight_months': 74, 'rung_tight': -0.03, 'base_tight': -0.08, 'rung_other': 0.93, 'base_other': 0.66}, IGSB_vs_LQD {'first': '2007-02', 'tight_months': 77, 'rung_tight': -0.01, 'base_tight': -0.1, 'rung_other': 0.75, 'base_other': 0.58}, HYBB_vs_HYG {'first': '2020-11', 'tight_months': 44, 'rung_tight': 0.46, 'base_tight': 0.58, 'rung_other': -0.07, 'base_other': -0.12}, gap_in_gap [-0.22, -0.08, -0.17] |
| `failure_default_wave` | failure:equity_bear | buying when wide loses first inside a default wave | no difference inside and outside equity_bear | undecided — next three months' hedged return after wide month-ends, inside and outside equity_bear; training months only | LQD {'wide_in_bear_n': 11, 'wide_in_bear_mean': 0.0599, 'wide_in_bear_months': ['2008-09', '2008-10', '2008-11', '2008-12', '2009-01', '2009-02', '2009-03', '2009-04', '2009-05', '2009-06', '2020-03'], 'wide_outside_n': 32, 'wide_outside_mean': 0.0017}, HYG {'wide_in_bear_n': 11, 'wide_in_bear_mean': 0.0813, 'wide_in_bear_months': ['2008-09', '2008-10', '2008-11', '2008-12', '2009-01', '2009-02', '2009-03', '2009-04', '2009-05', '2009-06', '2020-03'], 'wide_outside_n': 25, 'wide_outside_mean': -0.0019} |
| `failure_backstop` | failure:qe_expanding | a backstop ends the run before the selling runs out, so the trace-based re-entry is late | the trace turns off before 2020-03-23; blocked | undecided — not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes). What can be shown: the 2020 path of hedged credit and of the spread state (descriptive) | hedged_LQD_by_month {'2020-01': 0.0012, '2020-02': -0.0088, '2020-03': -0.0796, '2020-04': 0.0472, '2020-05': 0.0224, '2020-06': 0.0209, '2020-07': 0.025, '2020-08': -0.0114, '2020-09': -0.0065, '2020-10': 0.0041, '2020-11': 0.0349, '2020-12': 0.0031}, hedged_HYG_by_month {'2020-01': 0.0002, '2020-02': -0.0087, '2020-03': -0.0906, '2020-04': 0.0522, '2020-05': 0.0302, '2020-06': -0.0052, '2020-07': 0.051, '2020-08': -0.002, '2020-09': -0.0087, '2020-10': 0.0015, '2020-11': 0.0337, '2020-12': 0.0189}, p_by_month {'2020-01': 0.133, '2020-02': 0.3, '2020-03': 1.0, '2020-04': 0.917, '2020-05': 0.808, '2020-06': 0.733, '2020-07': 0.492, '2020-08': 0.6, '2020-09': 0.625, '2020-10': 0.517, '2020-11': 0.358, '2020-12': 0.217} |
| `failure_treasuries_sold` | failure:vol_spike | Treasuries fall with credit in a run, so the exit goes to bills | IEF positive on vol_spike days as reliably as on other days | **refuted** — daily excess returns over bills, 2002-08 to 2025-09; a spike day = the day's own VIX close at least 1.5x its 21-day low (corrected 2026-12-23: the first version read the VIX a day late, so it measured the day after: 48.2% up, -0.8 bp, holds) | spike_days 386, IEF_share_up_on_spike 0.598, IEF_share_up_other 0.51, IEF_mean_bp_on_spike 12.8, IEF_mean_bp_other 0.02, IEF_down_when_LQD_down_on_spike 0.306, first_day_of_a_jump {'days': 104, 'share_up': 0.798, 'mean_bp': 38.0}, to_2021 {'spike': {'days': 319, 'share_up': 0.618, 'mean_bp': 16.1}, 'other': {'days': 4571, 'share_up': 0.515, 'mean_bp': 0.4}}, 2022_to_2025-09 {'spike': {'days': 67, 'share_up': 0.507, 'mean_bp': -2.7}, 'other': {'days': 871, 'share_up': 0.481, 'mean_bp': -2.1}}, 2020-03-09_to_18 {'IEF': -0.038, 'LQD': -0.1894, 'HYG': -0.1478} |
| `failure_slow_outflows` | failure:rates_rising | in 2022 the trace fires with no fire sale and the step-out costs carry | a description of the cost; blocked | undecided — not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes). What can be shown: 2022's hedged credit and spread state (descriptive) | 2022_hedged_LQD -0.0919, 2022_hedged_HYG -0.162, 2022_p_range [0.108, 0.575], 2022_rates_rising_months 7 |
| `failure_issuer_quality` | failure:not measurable | frothy issuance lowers credit returns at any spread | not measurable: no free issuer-quality series in the lake | undecided — not measurable: no free issuer-quality series in the lake |  |
<!-- eda-checks:end -->

Second reading of `wide_spreads_pay` (after the results, the lead's review 2026-12-22): its committed rule holds the
row when both slopes are positive and the larger t is 2 or more. The recorded t (3.09, 1.90) used the tool's lag of 63
rows; at the right lag of 3 months they are 1.64 and 1.15, so the row would read undecided. The recorded verdict stays
as recorded.

Reading rules, written in `checks.py` before its first run: "holds" needs the stated sign and, where a t is given, a NW
t of 2 or more; `wide_after_selloffs` holds at two thirds of wide months after a loss, is refuted below one half.
Regime months use the regime at the month's last session. Rows that group returns by state read the training period
only and ran after the two looks were recorded.

## 3. Standard panels

Numbers in `results/panels.json`, `eda_results.json`; tables and charts on the owner page.

- **P1 signal and input audit:** BAA10Y read point in time at 393 business month-ends 1993-01 to 2025-09, none missing;
  range 1.28 to 6.06 (2008-11). The percentile is defined from 1998-01, one month after the plan's 1997-12, because
  the 60 month-ends are the previous ones. Wide months 23%, tight 21%. IEF betas fit to 2021-12: LQD 0.66 (t 7.73,
  233 months from 2002-08), HYG -0.18 (t -1.07, 176 months from 2007-05).
- **P2 linear relation:** beta of the month's hedged return to SPY's excess by the previous month-end fifth: HYG 0.68
  wide, 0.43 middle, 0.35 tight; LQD 0.28, 0.21, 0.25.
- **P3 tails:** the worst 5% of hedged months (2002-08 to 2025-09) by the previous month-end fifth: LQD 4 wide, 6
  middle, 4 tight of 14; HYG 5, 5, 2 of 12, against 17% and 16% of all months wide. The bad months are over-represented
  after wide month-ends.
- **P4 events, regimes and change over time:** next-quarter hedged return by fifth in the two halves of the training
  period: LQD wide +1.29% (t 0.94, 34) to 2011, +2.90% (t 2.21, 13) from 2012; tight -0.54% (9) and +0.07% (39). HYG
  wide +1.84% (t 0.54, 23) and +3.25% (t 2.07, 13). Episodes (percentile the month before, hedged LQD and HYG summed
  over the months): Lehman 2008-09 to 2009-03, 0.93, -8.6%, -18.6%; 2011-08 to 10, 0.54, -0.4%, +1.5%; 2015-12 to
  2016-02, 0.83, -2.8%, -1.2%; 2020-02 to 04, 0.13, -4.1%, -4.7%; 2022, 0.08, -9.2%, -16.2%. Regimes by fifth: equity_bear
  in 26% of wide months, 2% of middle, none of tight.
- **P8 redundancy:** correlation of the percentile with IDEA-094's VIX-curve alarm 0.26, IDEA-090's volatility-to-peak
  ratio 0.40 (LQD) and 0.56 (HYG), 63-session volatility 0.35 (LQD) and 0.59 (HYG). All below the plan's 0.7: not the
  same state. The base book's credit weight is not computed (no saved monthly series of it).

## 4. Failure conditions

The card's five *When it fails* lines against the plan's rows, one by one (owner page table 1):

| card's failure condition | proxy | plan row | result |
|---|---|---|---|
| spreads keep widening into a default wave | `equity_bear` | `failure_default_wave` | undecided by the plan's split; the failure did happen in 2008: wide at 2008-06 to 08 month-ends (percentile 0.87 to 0.93), next-quarter hedged LQD -11% to -13%, HYG -10% to -27%, all before `equity_bear` turned on in 2008-09. Wide months inside `equity_bear` (11: 2008-09 to 2009-06, 2020-03) were followed by +6.0% (LQD) and +8.1% (HYG). |
| a backstop ends the run early | `qe_expanding` | `failure_backstop` | not tested (needs the trace). Shown: hedged LQD -8.0% in 2020-03, +4.7% in 2020-04. |
| Treasuries sold in the same run | `vol_spike` | `failure_treasuries_sold` | refuted (corrected 2026-12-23): on the day of the jump IEF rose on 59.8% of 386 spike days vs 51.0% of others, mean +12.8 bp vs 0.0; to 2021 61.8%, +16.1 bp; 2022-01 to 2025-09 50.7%, -2.7 bp. The exception is the cash rush, 2020-03-09 to 18: IEF -3.8%. The first version (48% vs 52%, "holds") read the day after. Exit to bills all the same, for another reason: section 5. |
| slow rate-driven outflows (2022) | `rates_rising` | `failure_slow_outflows` | not tested (needs the trace). Shown: 2022 hedged LQD -9.2%, HYG -16.2%, percentile 0.11 to 0.58, never wide. |
| poor issuance quality | not measurable | `failure_issuer_quality` | not measurable |

## 5. Spec choices

- Monthly, month-end state, next-quarter horizon (63 sessions), as planned. Wide and tight are the fixed fifths.
- Hedge ratio to IEF fit once to 2021-12. HYG's is small and insignificant (-0.18), so its hedged return is close to raw.
- A spec would scale the base book's credit weight with the percentile, duration-hedged, exit to bills (not longer
  Treasuries: the test is about credit only and a move into Treasuries would be a second bet, on rates; they sheltered on
  spike days up to 2021 and not in 2022-25);
  the pace or cap of adding when wide has to be fixed before the trial, since the 2008 path shows wide getting wider.

## 6. Economic case

Who pays is documented (card, literature table); the premium after widening has the thesis's sign on both looks but is
weak at the right lag (t 1.64, 1.15). An informed sceptic would still say: it rests on the rebounds after 2008-09 and
2020-03 (without the seven signal months 2009-01..06 and 2020-03, LQD t 1.21, HYG t 0.35), and wide months outside
equity bear markets earned about nothing over the next quarter (LQD +0.17%, HYG -0.19%); adding when wide adds equity risk at the worst time
(P2, P3); and the half of the card that would avoid the losses (the run trace) is untested. The sign the thesis
predicts: positive slope of next-quarter hedged credit on the percentile; observed positive for both funds.

## 7. Predictive looks

Predictive looks: 2

Family `credit`, tier `novel`, horizon 63 sessions, time series, clock 2021-12-31, recorded once each on 2026-12-22
(`p7_looks.json`; signal-ledger rows 95, 96). Score: the spread percentile on each month's last session.

| look | question | slope a quarter (p from 0 to 1) | recorded t (NW 63 rows) | one-sided p | BH-adjusted p | t at the right lag (3 months) | one-sided p | months |
|---|---|---|---|---|---|---|---|---|
| P7-1 | hedged LQD, 2002-08 to 2021-11 | 2.22% | 3.09 | 0.0010 | 0.0069 | 1.64 | 0.050 | 230 |
| P7-2 | hedged HYG, 2007-05 to 2021-11 | 2.92% | 1.90 | 0.029 | 0.046 | 1.15 | 0.124 | 173 |
| P7-3 | run trace | not run, not counted | | | | |

The recorded t is the tool's: `run_look` passes the horizon in sessions (63) as the Newey-West lag in rows, but each
row is a month-end, so the 63-session returns overlap the next two or three rows and the right lag is 3 months
(`right_lag.py`, `results/right_lag.json`: same inputs and cut, reproduces the recorded t at lag 63 before reading lag
3; added after the lead's review). The ledger rows stay as recorded; the tool is fixed under G238.

How few months carry the result (a description of the recorded looks, not a look, not counted; monthly, by signal
month, training only, NW lag 3; slope of the next quarter's hedged return on the percentile):

| sample | hedged LQD: slope (t, months) | hedged HYG: slope (t, months) |
|---|---|---|
| all training months | 2.32% (1.96, 230) | 2.95% (1.25, 173) |
| without 2009-01..06 and 2020-03 | 1.28% (1.21, 223) | 0.75% (0.35, 166) |
| without 2008-07..2009-06 and 2020-03 | 1.63% (1.92, 217) | 2.66% (1.89, 160) |
| all months, the same quarter's SPY excess held fixed | 2.07% (2.31, 230) | 2.84% (2.13, 173) |

Seven rebound months carry most of it; dropping 2008's second half too brings the t back near 1.9, because those wide
months lost (wide got wider) and offset the rebound. Holding SPY fixed keeps the slope: the rebound is credit's own,
not only equity exposure. The earlier line "without 2008-07 to 2009-03 the slope is unchanged" dropped losing and
rebound months together and is withdrawn as a robustness claim.

Short window: the percentile from 1998-01 to 2002-12 rests on 60 to 119 previous month-ends, under ten years. 49 wide
months fall in that stretch; 5 of them (2002-08 to 2002-12) are in P7-1's sample, of LQD's 47 wide training months.
The six wide months 2003-01 to 06 already have the full ten years.

## 8. Conclusion

Recommendation: narrow
Reason: the spread level points the thesis's way but weakly at the right Newey-West lag (P7-1 t 1.64, P7-2 t 1.15) and mostly through the rebound months 2009-01..06 and 2020-03 (without them LQD t 1.21, HYG t 0.35), though it is credit's own (it survives holding SPY fixed); tight spreads widen on average but the t is 1.67 with calendar lags (first written as 2.37), so that link is undecided; the safe-rung tilt was refuted and the run-trace half is untested; so the card narrows to the spread level alone, sizing the base book's duration-hedged credit and exiting to bills, written as what it is (adding credit while spreads stay wide after a crash; LQD has seen five wide stretches to 2021, 2002-03, 2008-09, 2010-12, 2015-16 and 2020, and most of the gain comes from two of them, the rebounds of 2009 and 2020) and with the pace of adding when wide fixed in advance because in 2008 wide got wider.
Concluded: 2026-12-22
Lead decision: narrow (lead, 2026-12-22). The card keeps the spread level alone, as a sizing input for the base book's duration-hedged credit with the exit to bills. The safe-rung tilt is dropped. No trial now: the pace of adding when spreads are wide is fixed first, because in 2008 wide got wider. The run-trace half stays untested until ICI weekly flows and iShares NAV are downloaded by hand and signed off. Checked: `right_lag.py` re-run from the lake gives t 1.64 and 1.15; the few-months and SPY-held-fixed rows agree with the lead's own recomputation from monthly data.

## 9. Failure review

Not a close: written for the refuted row, the undecided pressure row and the 2008 failure.

### Where it failed

`safe_rungs_at_tight` (returns): the gap between the rung's and the base's return over volatility is smaller in tight
months than in others for all three pairs (VCSH -0.22, IGSB -0.08, HYBB -0.17). `wide_after_selloffs` (pressure) is
undecided at 62% of wide months after a loss (the line is two thirds). `failure_default_wave` is undecided by the
plan's split, but the failure happened.

### Why, in the data

Of 83 tight months, 9 are in 2005-07 and the rest from 2016 (2017-19: 28, 2021: 12, 2023-25: 29). In them VCSH and
IGSB had return over volatility near zero (-0.03, -0.01) and so did LQD (-0.08, -0.10): nobody earned, so the short
end had no extra edge; its usual edge sits in other months. HYBB exists only from 2020-11 (0.46 vs HYG 0.58 in tight
months). Pressure: the 2002-08 to 2003-06 wide months follow the 2002 sell-off, before LQD's first full month in the
lake, so the loss that preceded them cannot be seen. 2008: the spread was wide from 2008-06, and the worst quarter
came after; `equity_bear` turned on at 2008-09, so the plan's split put the losing months outside it.

### Scope comparison

| choice the card fixed | alternatives | what the data say |
|---|---|---|
| size credit by spread level | by volatility (IDEA-090), by the VIX curve (IDEA-094) | correlation 0.26 to 0.59, a different state; returns compared in a spec |
| at tight spreads, move to short and BB rungs | at tight spreads, hold less credit, more bills | safe rungs refuted; after tight months next-quarter hedged credit is near zero, so holding less is the direct form |
| exit to bills in a run | exit to Treasuries | corrected 2026-12-23: Treasuries did shelter on spike days up to 2021 (IEF up on 61.8%), not in 2022-25 and not in the cash rush of March 2020; bills keep the test about credit only |

### What to add

1. A spec for the spread level alone (the lead's call): month-end percentile scales the base book's duration-hedged
   credit, compared with the base book at equal volatility and drawdown; fix in advance a pace or cap for adding when
   wide.
2. The run trace: ICI weekly flows and iShares LQD and HYG daily NAV, free, by hand on the owner's yes, then
   verification and sign-off before part B and P7-3.
3. The pre-2002 sell-off for the pressure row: a free credit total-return series from the 1990s, if one exists; none in
   the lake now.
