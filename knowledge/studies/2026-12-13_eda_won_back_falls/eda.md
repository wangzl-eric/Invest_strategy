# EDA — IDEA-091 a fall that is half won back stays out of the book's risk window

*2026-12-22 · descriptive data to 2025-09-30, no P7 look (lake only) · plan: [eda_plan.md](eda_plan.md), committed 2026-12-13 and amended (section 9) on 2026-12-22, both before any data · checks: [checks.py](checks.py) · notebook: [eda.ipynb](eda.ipynb) · page: [数据探索](2026-12-22_IDEA-091_跌后涨回的月份_数据探索.html)*

**What the amendment changed** (lead, goal G264, pushed before any price was loaded): no pass chance (DX165), so
`power_measured` and section 6 were not run; `close` if `trace_better_forecast` is refuted or `returns_at_stake` is under
5 bp a year, else `conditioner`; the better forecast must also come more often in won-back months than in other falls; one
ordinary comparator (a 63-session half-life estimate) is shown and not judged; FRED from 1993 only (RES-001).

**Build check:** the rebuilt core gives the plan's invested shares (71.0% at the end of 2020-02, 31.4% at the end of
2020-03, 29.4 to 30.6% at the next eleven month-ends; 51.1%, 36.9% and 26.1% at the ends of 2008-08, 09 and 10), and the
study's copy of the allocator step agrees with the allocator at every rebalance.

Choices the plan left open (how a month is held, what "lasts" means, how the two horizons are combined) were written into
the docstring of [falls.py](falls.py) and committed before the first run. **One fix after the first run:** the core gave
BIL a weight before BIL traded, so the forecast series was empty and five checks stopped with an error; the fixed weights'
risk series now holds the risky ETFs only. The checks that had run do not use it and their numbers did not move.

## 1. Economic logic

Forced sellers (funds with redemptions, borrowers with margin calls) sell what they can, so most of a balanced book falls at
once. The card's claim was that when half of such a fall is back by the month-end the run is over, and the month should not
keep the book small for a year.

What the data showed: the falls are broad and are traded heavily, but the two later steps do not follow. A won-back month is
a small fall (median 0.83% of the book) that moves the one-year estimate by about 4%, so the book is hardly smaller for it.
And after a fall month, won back or not, the next quarter is usually **more** volatile than the one-year window said, so
taking the month out makes the forecast worse in most cases.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `realised_above_target` was refuted because volatility did pass its line of 2.3%, by a little (2.34%): the rule runs slightly more risk than meant.*

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** trace_better_forecast (trace), returns_at_stake (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** realised_above_target (realised_above_target).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_trade_in_falls` | who | Holders rush to sell what the book holds | volume ratio under 1.1 for three or more of the six | holds — 6 of 6 at 1.3 or more, 0 under 1.1; medians SPY 1.21, LQD 1.20, EMB 1.29, TIP 1.33, IEF 1.23, GLD 1.12 | SPY_falls 1.43, LQD_falls 1.33, EMB_falls 1.47, TIP_falls 1.44, IEF_falls 1.59, GLD_falls 1.43, SPY_other 1.06, LQD_other 1.11, EMB_other 1.2, TIP_other 1.14, IEF_other 1.21, GLD_other 1.15, fall_months 50 |
| `pressure_falls_are_broad` | pressure | A balanced book falls this much only when most of it falls together | under 4 of the six fell on average | holds — 5.06 of 6 in falls, 2.17 in windows of the same length elsewhere | fallen_in_falls 5.06, fallen_in_other_windows 2.17, fall_months 50, months_all_six 21 |
| `trace_cut_lasts` | trace | The window cuts the book and keeps it small for a year | back to the old share within three rebalances in half the cases or more | undecided — cut lasts in 47% of 19 months, back within three in 26%; the median month's share is 0.978 times the one before | months 19, lower_for_eleven 0.47, back_within_three 0.26, lower_by_a_tenth_for_eleven 0, median_share_after_over_before 0.978 |
| `trace_better_forecast` | trace | Once half is won back, leaving the month out forecasts risk better; before that, it forecasts worse | won-back months no better in half the cases or more, or no more often better than other falls | **refuted** — leaving the month out forecasts better in 39% of won-back months and 27% of other falls | won_share 0.387, other_share 0.272, won_short_share 0.3, won_short_n 20, won_short_years 8, won_short_error_usual 0.32, won_short_error_new 0.335, won_long_share 0.474, won_long_n 19, won_long_years 7, won_long_error_usual 0.457, won_long_error_new 0.457, other_short_share 0.2, other_short_n 30, other_short_years 13, other_short_error_usual 0.327, other_short_error_new 0.358, other_long_share 0.345, other_long_n 29, other_long_years 12, other_long_error_usual 0.383, other_long_error_new 0.392 |
| `returns_at_stake` | returns | The extra size is worth having | under 5 bp of the book a year without the two known runs | **refuted** — 2.2 bp a year without the two runs, 2.2 bp with them | bp_a_year 2.23, mean_extra_share 0.0137, premium_per_unit 0.0163, months_left_out 20, bp_a_year_with_the_runs 2.23, mean_extra_share_with_the_runs 0.0137 |
| `fail_pause` | failure:equity_bear | In a bear market the rebound is a pause and the run starts again | none written; reported only | undecided — 只记录，事先没有写推翻条件。 not worse inside | inside_months 1, inside_better_share 0.5, inside_error_usual 0.137, inside_error_without 0.137, inside_quarter_above_usual 1, outside_months 19, outside_better_share 0.38, outside_error_usual 0.4, outside_error_without 0.408, outside_quarter_above_usual 11 |
| `fail_rate_shock` | failure:rates_rising | A fall on rising yields goes on after a short rebound | none written; reported only | undecided — 只记录，事先没有写推翻条件。 not worse inside | inside_months 5, inside_better_share 0.4, inside_error_usual 0.415, inside_error_without 0.429, inside_quarter_above_usual 3, outside_months 15, outside_better_share 0.38, outside_error_usual 0.377, outside_error_without 0.383, outside_quarter_above_usual 9 |
| `fail_vol_stays` | failure:high_vol | Prices came back but the daily moves did not shrink (VIX above 25 at the rebalance) | none written; reported only | undecided — 只记录，事先没有写推翻条件。 worse inside | inside_months 7, inside_better_share 0.21, inside_error_usual 0.328, inside_error_without 0.348, inside_quarter_above_usual 5, outside_months 13, outside_better_share 0.48, outside_error_usual 0.42, outside_error_without 0.421, outside_quarter_above_usual 7 |
| `fail_no_hedge` | failure:stock_bond_corr_positive | Stocks and bonds fall together afterwards, so nothing in the core cushions the rest | none written; reported only | undecided — 只记录，事先没有写推翻条件。 not worse inside | inside_months 5, inside_better_share 0.4, inside_error_usual 0.188, inside_error_without 0.201, inside_quarter_above_usual 3, outside_months 15, outside_better_share 0.38, outside_error_usual 0.455, outside_error_without 0.461, outside_quarter_above_usual 9 |
| `coverage` | failure:coverage | Do the inputs cover the window? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | first_rebalance 2005-08-31, last_session 2025-09-30, latest_etf_start 2011-11-16, months 241, VIXCLS_first 1993-01-29, VXVCLS_first 2007-12-05, DTB3_first 1993-01-29, DGS10_first 1993-01-29 |
| `month_list` | failure:month_list | Which months does the rule touch? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | months 238, falls 50, won_back 20, other_falls 30, won_back_years 8, discovery_won_back 0, discovery_other_falls 3 |
| `definition_sensitivity` | failure:definition_sensitivity | Does the count hang on the two round numbers? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | 0.75N_fall 89, 0.75N_third 52, 0.75N_half 44, 0.75N_two_thirds 31, 1N_fall 50, 1N_third 26, 1N_half 20, 1N_two_thirds 15, 1.5N_fall 24, 1.5N_third 11, 1.5N_half 7, 1.5N_two_thirds 5 |
| `realised_above_target` | failure:realised_above_target | Does leaving months out make the book riskier than meant? | above 2.3% volatility means the rule buys its size by running more risk | **refuted** — volatility 2.34% with the rule, 2.28% without, target 2.1% | vol_with 0.0234, vol_without 0.0228, target 0.021 |
| `limits_bind` | failure:limits_bind | Do the risk limits stop the rule? | none written; reported only | undecided — 只记录，事先没有写推翻条件。 | gross_with_only 0, cap_with_only 10, gross_without 0, cap_without 59, gross_with 0, cap_with 69, rebalances 242 |
<!-- eda-checks:end -->

*Read the second header line the other way round (note, 2026-12-23).* The header is generated and lists every refuted failure
row as "not found". This row was phrased as a question about the good case, so refuted means the failure did occur: with the
rule the book ran at 2.34% volatility, above the 2.3% line (2.28% without it). The close does not depend on this row.

## 3. Standard panels

The charts are on the [exploration page](2026-12-22_IDEA-091_跌后涨回的月份_数据探索.html); every number below is computed by [falls.py](falls.py).

- **P1 signal and input audit:** 241 months from 2005-09 to 2025-09, 238 without the three discovery months. The core fell by
  a normal month or more inside 50 of them; 20 were half won back (in 8 separate one-year stretches), 30 were not. The median
  invested share from 2008 on is 55%, between 25% and 83%.
- **P4 events, regimes and change over time:** the rule raises the invested share by 1.4 points on average (between -5.2 and
  +13.3 points); by year the average differs by two points or more in 2006 to 2008, 2011, 2012, 2017, 2022 and 2025 (the largest: 49% against 43% in 2025).
- **P8 redundancy:** an inverted VIX curve occurred inside 59% of won-back months against 37% of all months, a VIX spike in
  40% against 31%, the realised-volatility stress state in 15% against 4%. Sizing the four slow bond funds as in IDEA-090
  would change the median cut around a won-back month from 2.7% to 2.4% of the invested share.

## 4. Failure conditions

| condition on the card | proxy | what was found |
|---|---|---|
| in a bear market the rebound is a pause | `equity_bear` | One won-back month inside: too few to say anything |
| a fall on rising yields goes on | `rates_rising` | 5 won-back months inside: no difference from outside (40% against 38% better without the month) |
| prices came back, the daily moves did not shrink | `high_vol` (VIX above 25) | Worse inside: leaving the month out helps in 21% of 7 months against 48% of 13 |
| stocks and bonds fall together afterwards | `stock_bond_corr_positive` | 5 months inside: no difference (40% against 38%) |

## 5. Spec choices

None: the recommendation is to close, so no spec is written and no design choice goes to the base book.

## 6. Economic case

**Who** (forced sellers) held: dollar volume in falls was 1.3 to 1.6 times its usual level for all six, about 1.1 to 1.2 in
other months. **Pressure** held: 5.1 of the six fell in a fall month, 2.2 in windows of the same length elsewhere. **Trace**
did not hold: the cut is tiny (the median won-back month changes the invested share by 2%), and leaving the month out
forecasts better in only 39% of won-back months. **Returns** did not hold: 2.2 bp of the book a year. An informed sceptic
would accept that a one-year window reacts slowly and would point out that it is slow on the way up as much as on the way
down: after a fall the risk is higher than it says, not lower. The sign the thesis predicts (less volatility after a
won-back month than the window says) is not there: the median is 1.10 times the window.

## 7. Predictive looks

Predictive looks: 0

A look reads the training period only, to 2021-12-31 (DX52). None was planned and none was run.

## 8. Conclusion

Recommendation: close
Reason: both lines of the rule fixed before the data are crossed: leaving a won-back month out forecasts risk better in only 39% of cases (the line was more than half), and the extra size is worth 2.2 bp of the book a year (the line was 5).
Concluded: 2026-12-22
Lead decision: close (lead, 2026-12-22). Recomputed from the raw ETF files with separate code: the same 50 fall months and the same 20 won-back months; leaving the month out forecasts better in 30% of them for the next quarter and 47% for sessions 64 to 252 (39% on average, other falls 27%); the invested shares around 2008 and 2020 agree. The size at stake is 3.1 bp of the book a year when idle money always earns the bill rate and 2.2 bp as computed here, where it earns nothing before BIL traded; both are under 5. Added by the lead after the run, volatility only ([long_history.py](long_history.py)): the answer is the same on longer histories. On SPY from 1994 the month is better left out in 38% of 40 won-back falls, and on a 60/40 mix, SPY and IEF at equal volatility, LQD and GLD in 30% to 44%, never in half; SPY's next quarter runs at 1.08 times the window after won-back falls, 1.10 after the others and 0.85 after calm months. There is no curve because there is nothing to see in one: the rule adds 1.4% of the book on average. Kept as a risk warning: a rebound says nothing about calmer days. If the book's one-year window is ever changed, the direction is a faster estimate and not the removal of days; IDEA-048 tested a two-speed one on another book (FAIL, provisional), so no card is written now.

## 9. Failure review

*Everything in this section after "Where it failed" was looked at after the run (post hoc). It changes no verdict. It reads
volatility and weights only, never a return after a signal, on the same window as the checks (to 2025-09-30); the deciding
shares are also given with nothing after 2021-12-31 read.*

### Where it failed

The **trace** link, `trace_better_forecast`, decided the result: leaving a won-back month out of the 252-session window gives
a smaller forecast error in 39% of the cases (30% for the next quarter, 47% for sessions 64 to 252) against a line of more
than 50% and an expectation of 67%. The second condition, added before the data, did not trigger: other falls did even worse
(27%). The **returns** link failed too (2.2 bp a year against 5), and would have closed the card on its own.

### Why, in the data

**After a fall, risk is above the window, not below it.** Over the next 63 sessions the fixed weights were more volatile than
the one-year window said in 58% of fall months (median 1.10 times), against 35% of other months (median 0.89). Won back or
not makes no difference: 1.10 and 1.10. Taking the fall's sessions out lowers an estimate that was already too low.

**The won-back months are small falls, so there is nothing to give back.** Their median fall is 0.83% of the book and the
largest 1.66% (2025-04). Removing one changes the one-year estimate by -4% at the median. The invested share after such a
month is 0.978 times the one before at the median. The cut does linger (lower at all of the next eleven month-ends in 47% of
cases, back within three in 26%), but in none of the cases is it a tenth lower for that whole year.

**The motivating case is not a won-back month on the core.** In March 2020 the core fell 8.11% and had won back 49.0% at the
month-end, one point under the line. The 64% in the plan's prior looks belongs to the recorded book with its trend gate. Had
it counted, the usual window's forecast for the next quarter was 4.89% against 4.87% realised, and without March 1.97%. For
sessions 64 to 252 (2.82% realised) leaving it out would have been closer.

**Autumn 2008 is the other way round:** September and October won back 14% and 25%, so the rule does not touch them, and it
would have been badly wrong: at those two month-ends the usual window said 2.9%, without the month 2.0% and 1.9%, and the
next quarters ran at 9.4% and 4.2%.

**The months, won back (20):** 2006-03, 2006-06, 2007-06, 2007-12, 2008-02, 2008-06, 2008-07, 2008-11, 2010-12, 2011-08,
2011-11, 2016-09, 2016-12, 2017-03, 2018-12, 2022-02, 2022-05, 2022-07, 2022-10, 2025-04.

### Scope comparison

Choices the card fixed by assumption: the share won back (one half), what is removed (the whole month) and that the answer to
a slow window is removing days at all. The same fall months, share of cases with a smaller error than the usual window:

| choice | won-back months | won back, share better | other falls, share better | won back, to 2021-12 | other, to 2021-12 |
|---|---|---|---|---|---|
| half won back, the month removed (the card) | 20 | 39% | 27% | 43% | 29% |
| a third won back | 26 | 35% | 28% | 38% | 31% |
| two thirds won back | 15 | 28% | 33% | 32% | 37% |
| only the fall's own sessions removed | 20 | 36% | 37% | 40% | 39% |
| nothing removed, a 63-session half-life estimate | 20 | 59% | 51% | 53% | 37% |

Every way of removing days is worse than keeping them, in both samples. The rebound's size carries no steady information:
with two thirds or with only the fall's sessions removed, won-back months are no better than other falls. The faster estimate
is closer somewhat more often and on average about as close (mean error 0.317 against 0.320 for the next quarter, 0.460
against 0.457 beyond it).

### What to add

1. **Nothing that removes days from the window.** The evidence points the other way: after a fall of a normal month, won
   back or not, risk tends to be higher than the one-year window says.
2. **A faster volatility for the size after a fall** is the one hypothesis that follows (ranked second; rough prior that it
   improves the book: low, under one in three). Mechanism: volatility clusters, and 252 sessions take in a new level slowly
   in both directions. What changes: the estimate that sizes the core, after any month with a normal-month fall. Who pays:
   nobody; it is a choice of risk estimate. Data: the lake is enough. It is not new ground: the two-speed estimate of
   IDEA-048 failed its recorded conditional test on a risk-parity book (provisional), and here the faster estimate is barely closer on average. No card is written
   for it now.
3. **A lower line, so that March 2020 counts, is not recommended:** with a third the forecast is still worse in 65% of
   the cases.

A better idea would have to say which falls are followed by calm, with something other than the rebound, and be judged on
more runs than the two in this record.
