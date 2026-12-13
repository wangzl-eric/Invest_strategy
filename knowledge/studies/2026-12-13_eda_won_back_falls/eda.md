# EDA — IDEA-091 a fall that is half won back stays out of the book's risk window

*2026-12-13 · researcher ml-lit-basis, theme base-book · descriptive data to 2025-09-30, no P7 look (lake only) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb) · page for the owner, in Chinese: [page.html](page.html)*

**Recommendation: close.** Leaving the month out does not make the risk forecast better (22 of 45 cases). The extra size
is worth 2 bp of the book a year against the plan's line of 5. And the rule would not have touched March 2020, the case it
was written for.

| what | kind | made on | data to |
|---|---|---|---|
| the 15 checks as planned (section 2, `eda_results.json`) | new run; the plan was committed before any price was read | 2026-12-13, 15:16 SGT, at `8997129a` | 2025-09-30 |
| the same 15 checks with untraded closes carried forward (`clean_prices.py`, `data/clean/`) | post hoc, after the first run was seen; no rule and no line changed | 2026-12-13, 15:26 | 2025-09-30 |
| how the book's risk estimate reacts (`estimator.py`, section 9) | post hoc | 2026-12-13, 15:33 | 2025-09-30 |
| the core, 60/40 and SPY (`baseline.py`, section 3) | new run of the baselines, not of the rule | 2026-12-13, 15:28 | 2025-09-30 |
| the return of the core with the rule | design only, not run | | |

**Which prices.** The planned run took the lake's closes as they are, and one of them is false: the copper fund CPER
closes 33% down on 2014-12-04 on zero volume and is back the next day (a second such print: 2015-02-02). The data tracker's
rule since 2026-10-18 is that a close without a trade is not a price. The plan overlooked it. So the same checks ran again
with the last traded close carried forward. The text and the charts use that second run; where it differs, the planned
run's number follows in brackets. The recommendation is the same on both.

## 1. Economic logic

The core sizes itself by the volatility of its last 252 sessions: twice the volatility, half the size. The card's worry was
that a two-week rush for cash stays in that window for a year after it is over. Its rule was that a month in which the core
fell by a normal month's volatility (0.61%) and won back at least half by the rebalance leaves the window. The data do not
support it.

- **The rush is real.** In 58 [50] such falls the six funds followed traded 1.34 to 1.56 times their usual dollar volume
  between the high and the low, and 5.1 [5.2] of the six fell together. In calm months 2.3 do.
- **Half won back does not mean over.** In 12 of the 23 [10 of 20] months that won back half, the next quarter was wilder
  than the usual window said. A rebound is itself made of large daily moves.
- **One month moves the forecast little, and the forecast misses by a lot.** Leaving the month out lowers the forecast by
  3.3% at the median. The usual forecast misses the next quarter by 21% at the median and the three quarters after it by
  38%, on both sides, because of what comes later (Lehman after July 2008, the calm of 2017 after late 2016). So leaving the
  month out is closer in 22 of 45 cases [20 of 39], a coin toss.
- **The rule misses the case it was written for.** In March 2020 the core fell 8.1% and had won back 49% by the rebalance.
  Had the rule fired, it would have forecast 2.1% a year for a quarter that came in at 4.9%. The usual window said 5.2%. It
  was right for that quarter and too slow for the next three (2.8%).
- **It is worth little.** The rule adds 1.7 [1.4] points of size on average. At the core's own premium, 1.2% [1.3%] a year
  per unit invested, that is 2.1 bp [1.8 bp] of the book a year. To reach 5 bp the premium would have to be 2.4 times what
  it was.

## 2. Implications: results

The table is the planned run, as `eda run` wrote it. The clean-price run is compared below it.

<!-- eda-checks:start -->
> **Chain links refuted:** returns_at_stake (returns).
> **Failure conditions not found in the data:** power_measured (power_measured).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_trade_in_falls` | who | Holders rush to sell what the book holds: dollar volume is high from the book's high to its low | mean ratio under 1.1 for three or more of the six | holds — weak evidence: every sale has a buyer, so volume shows hurry, not direction | falls 50, ratio {'SPY': 1.43, 'LQD': 1.33, 'EMB': 1.45, 'TIP': 1.44, 'IEF': 1.59, 'GLD': 1.43}, ratio_median {'SPY': 1.21, 'LQD': 1.2, 'EMB': 1.28, 'TIP': 1.33, 'IEF': 1.23, 'GLD': 1.12}, calm_months_ratio {'SPY': 1.05, 'LQD': 1.13, 'EMB': 1.22, 'TIP': 1.17, 'IEF': 1.22, 'GLD': 1.15}, funds_at_1.3_or_more 6 |
| `pressure_falls_are_broad` | pressure | A balanced book falls this much only when most of it falls together | under 4 of 6 on average | holds — share of the listed funds that fell from the core's high to its low, times six | falls 50, fell_of_six 5.18, fell_of_six_calm_months 2.31, by_fund {'SPY': 0.84, 'LQD': 0.94, 'EMB': 0.95, 'TIP': 0.9, 'IEF': 0.78, 'GLD': 0.78}, months_with_fewer_than_six_listed 7 |
| `trace_cut_lasts` | trace | The window cuts the book and keeps it small for a year | back to the old share within three rebalances in half the cases or more | undecided — weights only; month by month in data/months.csv | cases 19, lower_all_year_share 0.47, back_within_three_share 0.32, mean_invested_before 0.537, mean_invested_after 0.52 |
| `trace_better_forecast` | trace | Once half is won back, leaving the month out forecasts risk better; before that, it forecasts worse | won-back months: no smaller error in half the cases or more | undecided — volatility only; the weights held before the fall, kept fixed | won_back_months 20, cases 39, better_without_share 0.51, by_horizon {'quarter': 0.5, 'rest': 0.53}, mean_error_usual 0.395, mean_error_without 0.389, other_falls 30, other_cases 59, other_better_without_share 0.39, other_by_horizon {'quarter': 0.37, 'rest': 0.41}, other_mean_error_usual 0.359, other_mean_error_without 0.368, known_runs_vol_pct {'2008-09-30': {'usual': 3.11, 'without': 2.1, 'real_quarter': 9.44, 'real_rest': 4.04}, '2008-10-31': {'usual': 3.15, 'without': 2.1, 'real_quarter': 4.2, 'real_rest': 2.48}, '2020-03-31': {'usual': 5.16, 'without': 2.1, 'real_quarter': 4.87, 'real_rest': 2.82}} |
| `returns_at_stake` | returns | The extra size is worth having: at least 5 bp of the book a year without the known runs | under 5 bp a year | **refuted** — the ordinary premium times the extra size, averaged over all months; no return after a flagged month is read | bp_a_year 1.8, core_excess_return_per_unit_invested_a_year 0.013, without_known {'extra_invested_mean': 0.0137, 'bp_a_year': 1.8, 'rebalances_changed': 126}, with_known {'extra_invested_mean': 0.0137, 'bp_a_year': 1.8, 'rebalances_changed': 126} |
| `fail_pause` | failure:equity_bear | In a bear market the rebound is a pause and the run starts again | - (reported) | undecided — volatility only | months_inside 1, months_outside 19, gain_inside 0.042, gain_outside 0.003, next_quarter_wilder_than_usual_window 10, next_quarter_read 20 |
| `fail_rate_shock` | failure:rates_rising | A fall on rising yields goes on after a short rebound | - (reported) | holds | months_inside 5, months_outside 15, gain_inside -0.013, gain_outside 0.011 |
| `fail_vol_stays` | failure:high_vol | Prices came back but the daily moves did not shrink (VIX above 25 at the rebalance) | - (reported) | holds | months_inside 7, months_outside 13, gain_inside -0.01, gain_outside 0.014 |
| `fail_no_hedge` | failure:stock_bond_corr_positive | Stocks and bonds fall together afterwards, so nothing in the core cushions the rest | - (reported) | holds | months_inside 5, months_outside 15, gain_inside 0.001, gain_outside 0.007 |
| `coverage` | failure:coverage | The inputs cover the window | - (reported) | holds — the core equals the repaired allocator's on every rebalance | first_return {'SPY': '2002-01-02', 'IWM': '2002-01-02', 'EFA': '2002-01-02', 'EEM': '2003-04-15', 'EWJ': '2002-01-02', 'SHY': '2002-07-31', 'IEF': '2002-07-31', 'TLT': '2002-07-31', 'TIP': '2003-12-08', 'LQD': '2002-07-31', 'HYG': '2007-04-12', 'EMB': '2007-12-20', 'GLD': '2004-11-19', 'SLV': '2006-05-01', 'USO': '2006-04-11', 'CPER': '2011-11-16', 'DBA': '2007-01-08', 'GSG': '2006-07-24', 'SGOV': '2020-06-02', 'BIL': '2007-05-31'}, fred_first {'DGS10': '2002-01-03', 'DTB3': '2002-01-03', 'VIXCLS': '2002-01-03', 'VXVCLS': '2007-12-05'}, last_session 2025-09-30, first_rebalance 2005-08-31, months 241, replay_gap 2.8e-17 |
| `month_list` | failure:month_list | Which months the rule touches | - (reported) | holds — nothing after the rebalance is read; each month's facts in data/months.csv | months 241, won_back 20, not_won_back 33, won_back_months 2006-03 2006-06 2007-06 2007-12 2008-02 2008-06 2008-07 2008-11 2010-12 2011-08 2011-11 2016-09 2016-12 2017-03 2018-12 2022-02 2022-05 2022-07 2022-10 2025-04, not_won_back_months 2005-10 2006-05 2006-12 2008-05 2008-09 2008-10 2009-02 2010-05 2010-11 2011-09 2013-05 2013-06 2013-08 2014-09 2014-12 2015-08 2016-11 2018-02 2018-04 2018-10 2019-09 2020-02 2020-03 2021-09 2021-11 2022-01 2022-03 2022-04 2022-06 2022-08 2022-09 2023-02 2024-12, flagged_on_the_rules_own_value 21, only_there 2008-08, only_here none |
| `definition_sensitivity` | failure:definition_sensitivity | The count does not hang on the two round numbers | - (reported) | holds — the rule stays at 1 and a half; known runs left out | 0.75_months_third 52, 0.75_months_half 44, 0.75_months_two_thirds 31, 1_months_third 26, 1_months_half 20, 1_months_two_thirds 15, 1.5_months_third 11, 1.5_months_half 7, 1.5_months_two_thirds 5 |
| `realised_above_target` | failure:realised_above_target | Leaving months out makes the book riskier than meant | - (reported) | holds — above 2.3% would mean the rule buys its size with more risk; volatility only | target 0.021, usual_window 0.0229, with_the_rule 0.0234, with_the_rule_known_runs_left_in 0.0234 |
| `limits_bind` | failure:limits_bind | The risk limits stop the rule | - (reported) | holds | rebalances 242, gross_binds_usual 0, gross_binds_only_with_rule 0, cap_binds_usual 59, cap_binds_only_with_rule 10 |
| `power_measured` | failure:power_measured | Pass probability at the unit of analysis (won-back months, those under a year apart as one) | under 0.10 | **refuted** — the plan's table gives 0.071 at five and 0.105 at ten | won_back_months 20, independent_groups 7, effective_number 5.1, pass_probability 0.072, pass_probability_if_all_groups_were_equal 0.085, groups ['2006-03 to 2006-06', '2007-06 to 2008-11', '2010-12 to 2011-11', '2016-09 to 2017-03', '2018-12', '2022-02 to 2022-10', '2025-04'], extra_size_sum [0.3, 0.54, 1.06, 0.42, 0.02, 0.5, 0.47], prior_d 0.2, n_trials 2 |
<!-- eda-checks:end -->

Planned run against clean prices, for the rows the conclusion rests on. Two results change their word, none changes the
recommendation.

| check | as planned | clean prices |
|---|---|---|
| months won back / not won back | 20 / 33 | 23 / 38 |
| `trace_better_forecast` | 51% of 39 cases, undecided | 49% of 45 cases, **refuted** |
| `returns_at_stake` | 1.8 bp a year, refuted | 2.1 bp a year, refuted |
| `trace_cut_lasts` | 47% of 19 months, undecided | 50% of 22 months, undecided |
| `fail_no_hedge` (error saved inside / outside the state) | 0.001 / 0.007, holds | 0.001 / 0.000, **refuted** |
| `realised_above_target` (usual window / with the rule) | 2.29% / 2.34%, holds | 2.33% / 2.39%, holds |
| `power_measured` | 0.072, refuted | 0.070, refuted |

Notes on the table:
- **How the forecast is scored.** The weights held before the fall are kept fixed. Each window gives them a volatility; the
  error is the absolute log of that over the volatility that came. Only volatility is read, never a return. An error of 0.19
  means the forecast was 21% off.
- **How sure.** The returns link is refuted by a wide margin. The trace is refuted by its own line, but the 23 months sit in
  7 stretches of time (4.9 effective), so the honest reading is "no sign of a gain", not "proof of none". The plan asked for
  two thirds of the cases.
- **Falls that were not won back** are the control. Leaving them out is closer in only 36% of 69 cases [39% of 59]. The
  direction the card expected is there, and it stops at a coin toss for the months the rule picks.
- `returns_at_stake` gives the same number with and without the three known runs because the rule fires in none of them.
- `replay_gap` is the largest gap between the weights rebuilt here and those of the book's own allocator: none.
- `month_list`: judged on the running book's own value (as the rule would be) one more month qualifies, 2008-08.
- The three runs read before the plan (2008-09, 2008-10, 2020-03) are in none of the counts above. Only the list of 38
  months and panel P4 include them.

## 3. Standard panels

![deepest fall in each month and the share won back](eda_assets/falls.png)
![forecast over realised volatility, month by month](eda_assets/forecast.png)
![size of the core with and without the rule](eda_assets/size.png)

- **P1 signal and input audit.**
  - 241 months, first rebalance 2005-08-31, last session 2025-09-30. Both datasets are WARN, signed off. The core starts
    with the funds listed at the time and takes a new fund in as the plan fixed before any run.
  - The deepest fall inside a month is 0.39% at the median, 0.61% at the upper quartile and 8.1% at most. A quarter of the
    months fall by a normal month or more; 38% of those have won back half by the rebalance.
  - The core is 57% invested at the median, 27% and 79% at the 5% and 95% quantiles.
- **P4 events, regimes and change over time.**
  - The 23 months: four each in 2008 and 2022, three in 2016, two each in 2006, 2007, 2011 and 2015, one each in 2010, 2017,
    2018 and 2025.
  - Share of all / won-back / not-won-back months inside a state: `rates_rising` 12 / 22 / 26%, `high_vol` 17 / 30 / 37%,
    `equity_bear` 6 / 4 / 16%, `stock_bond_corr_positive` 20 / 22 / 21%, `vol_spike` 7 / 4 / 29% (the last column counts the
    three known runs).
- **P8 redundancy** (in the month / still at the rebalance; no return).
  - `vol_spike` (IDEA-052): 39 / 4% of the won-back months, 54 / 26% of the others, 32 / 7% of all.
  - Inverted VIX curve (G118): 48 / 13%, 60 / 23% and 34 / 8%.
  - `rv_stress`: 13 / 13%, 3 / 0% and 5 / 3%.
  - A spike that has faded and a price that has come back are largely the same news, so a VIX condition would add little.
  - With IDEA-090's sizing of the four slow bond funds the average cut over these months is 2.5% instead of 3.6%. The two
    cards would save parts of the same cut.

**The core's own past, the baseline the rule would have had to beat.** The rule's own curve comes with a recorded test; at a
pass probability of 0.07 there is none to run.

![core, 60/40 and SPY on two common scales](eda_assets/baseline.png)

| 2005-09 to 2025-09, net of 5 bp a side | Sharpe | over cash a year | volatility | deepest fall | over cash at a 10% deepest fall | deepest fall at 10% volatility |
|---|---|---|---|---|---|---|
| core, without the rule | 0.27 | 0.63% | 2.3% | −8.2% | 0.78% | −31.6% |
| 60/40 | 0.62 | 6.75% | 10.8% | −32.6% | 2.03% | −30.3% |
| SPY, bought and held | 0.55 | 10.56% | 19.3% | −55.2% | 1.81% | −31.5% |
| SPY at the core's beta of 0.06, rest in cash | 0.55 | 0.64% | 1.2% | −3.1% | 1.81% | −31.5% |

## 4. Failure conditions

The number is the forecast error saved by leaving the month out, inside / outside the state (negative: the forecast got
worse). Each state holds a handful of months, so this is description, not a test.

- **`equity_bear`, the rebound is a pause.** Undecided: one month (2008-11) is inside the state.
- **`rates_rising`, the fall goes on after a short rebound.** Holds: −0.013 over 5 months against +0.004 over 18.
- **`high_vol`, prices are back and the daily moves are not smaller.** Holds: −0.010 over 7 months against +0.005 over 16.
- **`stock_bond_corr_positive`, nothing cushions the rest.** Not seen: 0.001 over 5 months against 0.000 over 18
  [0.001 against 0.007].
- **The rule buys size with risk.** Holds. The core already runs at 2.33% against its target of 2.1%, and would run at 2.39%
  with the rule. The window is not too careful on average.
- **Autumn 2008.** The rule makes the book smaller, not larger, from September 2008 (32.8% against 37.0% invested). A month
  that leaves the window is replaced by older days, the covariance uses only days on which every fund has a return, and EMB
  was nine months old. So September's days weigh 17% of the window instead of 11%. Any rule that drops days from a window
  shared by young funds has this problem.

## 5. Spec choices

None recommended. One change will suggest itself: a line at 45% instead of one half would take March 2020 in. It should not
be made. It fits the rule to one event, and in that event leaving the month out makes the forecast of the next quarter far
worse (2.1% against 4.9% realised).

## 6. Prior and power

- **Prior.** The plan's $d$ of 0.20 stays as written. Nothing here argues for more.
- **Power.** 0.070 [0.072] at the unit of analysis: 7 independent stretches, 4.9 effective, `n_trials` 2. The line is 0.10
  (DX130).

## 7. Predictive looks

Predictive looks: 0

The plan declared none. No return after a flagged month was read, and no ledger row was written.

## 8. Conclusion

Recommendation: close
Reason: The who and pressure links hold (dollar volume 1.3 to 1.6 times usual, 5.1 of six funds falling together), but the trace the rule needs does not: after a month in which half was won back, leaving it out gave the closer volatility forecast in 22 of 45 cases (20 of 39 in the run as planned), because the month moves the forecast by about 3% while the forecast misses by 20 to 40% anyway. The extra size is worth 2 bp of the book a year against the 5 bp line, the pass probability is 0.07 against 0.10, and the rule would not have fired in March 2020. A conditioner would need the trace, so it is close.
Concluded: 2026-12-13
Lead decision: pending

## 9. Observed, not tested

Seen on the way. None of it changes the verdict, and none of it has been tested.

1. **One false copper price halves the core for 14 rebalances.** With CPER's untraded close of 2014-12-04 in the window the
   core is 44% smaller on average from 2014-12-31 to 2016-01-29, although CPER is 1.3% of the book. The allocator shrinks its
   covariance toward a common variance, $\hat\Sigma=(1-\delta)S+\delta\mu I$: every fund's variance moves toward the average
   of all of them, by the share $\delta$. The false print lifts both the average $\mu$ and the share, from 6% to 54%, and so
   the estimated volatility of SHY, the largest holding, from 3.2% to 14.1%; its own history says 0.8%.

   | 2014-12-31 | size with the false price | size without it | SHY volatility with it | without it |
   |---|---|---|---|---|
   | the allocator's estimate | 35% | 75% | 14.1% | 3.2% |
   | plain sample covariance | 81% | 81% | 0.8% | 0.8% |
   | each fund's own variance, correlations shrunk | 82% | 82% | 0.8% | 0.8% |

   The core's Sharpe hides it (0.29 with the false prices, 0.27 without: 2015 was a losing year, so being small was luck).
   Only the chart of the size shows it. No code in the base book's path masks an untraded close. The rule for it was
   recorded as ETF-KI-1 on 2026-10-18 and left the open list on 2026-11-07, when a different issue filed under the same
   number was resolved. It is open again as ETF-KI-7.
2. **Equal risk is not equal.** The same shrinkage overstates the calmest funds every month. Measured by the plain
   covariance, Treasuries carry 14% of the core's risk instead of 20%, and 7% at the end of March 2020. Shrinking only the
   correlations would also have forecast the next quarter better: mean error 0.29 against 0.32, closer in 63% of 239 months,
   about the same in both halves of the sample, and no different over the three quarters after. It has a cost: the average
   size would go from 54% to 58%, and the core's realised volatility from 2.3% to 2.5% a year, further above the 2.1%
   target. The overstated variances are a hidden margin of safety today. This is volatility only; whether to change the
   allocator is a design choice for before the book's first run, and it is shared code.
3. **The core earned what its small stock exposure earned.** Over 20 years it made 0.63% a year over cash at 2.3%
   volatility. SPY held at the same beta of 0.06 made 0.64% at 1.2%. A better base book has to come from the trend and carry
   sleeves, which are not in the core.
4. **Falls come about twice as often when rates are rising** (12% of all months, 22 to 26% of the months with a normal
   fall). Three of the five sleeves are bonds.
5. **After March 2020 the window was right for one quarter and slow for three.** The known answer is a volatility estimate
   with two speeds. IDEA-048 tested it on each fund's weight and it failed; on the size of the whole book it is untested.
