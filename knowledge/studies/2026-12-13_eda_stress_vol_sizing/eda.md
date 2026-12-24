# EDA — IDEA-090 sizing credit, EM debt and TIPS on a stress volatility

*2026-12-22 · descriptive data to 2025-09-30, no P7 look (lake only) · plan: [eda_plan.md](eda_plan.md), committed 2026-12-13 before any data · checks: [checks.py](checks.py) · notebook: [eda.ipynb](eda.ipynb) · page: [数据探索](2026-12-22_IDEA-090_按压力期波动定仓_数据探索.html)*

**Three deviations from the plan, forced after it was written (goal G263):**

1. `BAA10Y` and `DGS10` are read from 1993-01-01, not 1986: the years before are a reserved window (RES-001).
   `trace_longer_memory` therefore reads 1993-01-01 to 2008-08-29. No earlier value was loaded.
2. No pass chance is computed or quoted (DX165). `power_measured` and section 6 of the plan were not run, and rules 2 and 3 of
   that section fall away. What stays of the rule fixed before the data: `close` if `pressure_jump_is_theirs` or
   `trace_peak_covers` is refuted, otherwise `conditioner`.
3. `trace_peak_covers` is nearly true by construction: the 2008 peak is so high that only spring 2020 beat it, and spring
   2020 is left out of every check. Spring 2020 and the months before autumn 2008 are shown beside it.

Choices the plan left open (which months count as spring 2020, mean or median in a summary) were written into the
docstring of [stress_vol.py](stress_vol.py) and committed before the first run of the checks.

## 1. Economic logic

Funds that promise cash every day hold bonds that take days to sell. When many holders want out at once there is no bid, so
the fund's price falls until someone with spare cash buys. Holders are paid a little in calm months for carrying that
risk. The card's claim was about **size**: a book that sizes these four on their last 63 sessions of volatility holds the
most of them just before such a run, and the fund's own worst quarter so far is a better number.

What the data showed: the funds' shares do trade heavily in their jump months, and in the two runs for cash (autumn 2008,
spring 2020) the four jumped far more than stocks, Treasuries and gold (TIP in 2008 excepted). In ordinary bad months they did not: at the 95th
percentile the four jump as much as the liquid three, and the calm-then-surprise pattern is no stronger than in stocks or
gold.
The stress number is so much higher than the usual one (on average $g = 0.20$) that the rule is a permanent cut of four
fifths of the four funds, not a timing rule.

## 2. Implications: results

> Which day: `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** pressure_jump_is_theirs (pressure), trace_calm_hides_it (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_trade_in_stress` | who | Holders rush to trade the four when the jump comes | volume ratio of the jump months under 1.2 in two or more funds | holds — 4 of 4 funds at 1.5 or more, 0 under 1.2; medians LQD 1.37, HYG 1.99, EMB 1.54, TIP 1.62 | LQD_jump_months 1.51, HYG_jump_months 2.15, EMB_jump_months 1.95, TIP_jump_months 1.72, LQD_other_months 1.15, HYG_other_months 1.18, EMB_other_months 1.28, TIP_other_months 1.24 |
| `pressure_jump_is_theirs` | pressure | The volatility of the four jumps by more than that of liquid assets | median of the four at or below the median of SPY, IEF and GLD | **refuted** — four / liquid 1.00 (expected 1.25 or more); with spring 2020 1.01 | p95_J_LQD 1.46, p95_J_HYG 2.08, p95_J_EMB 1.89, p95_J_TIP 1.45, p95_J_SPY 1.84, p95_J_IEF 1.55, p95_J_GLD 1.68, four_median 1.68, liquid_median 1.68, ratio 1, ratio_with_spring 1.01 |
| `trace_calm_hides_it` | trace | The calmer the last quarter, the larger the surprise, and more so for the four | not more negative than the liquid three in two or more of the four | **refuted** — 4 of 4 negative, 0 of 4 more negative than the liquid median -0.35 | rank_corr_LQD -0.31, rank_corr_HYG -0.33, rank_corr_EMB -0.3, rank_corr_TIP -0.28, rank_corr_SPY -0.35, rank_corr_IEF -0.2, rank_corr_GLD -0.35, liquid_median -0.35 |
| `trace_peak_covers` | trace | The worst stretch so far covers most later months | share of month-ends covered under 95% | holds — S covers 100.0%, sigma 59.2%; nearly true by construction. Before autumn 2008: LQD 91% of 70, HYG 85% of 13, EMB 60% of 5, TIP 91% of 53 | covered_LQD 1, covered_HYG 1, covered_EMB 1, covered_TIP 1, pooled_S 1, pooled_sigma 0.592 |
| `trace_longer_memory` | trace | Autumn 2008 was not beyond memory for credit; only the funds were too young to remember | ratio under 0.5 on the Baa record | holds — Baa from 1993 0.65, LQD's own 0.19 | ratio_baa_from_1993 0.65, ratio_lqd_own_record 0.19, baa_first_day 1993-01-05, baa_peak_day 1994-06-17, lqd_peak_day 2008-02-20 |
| `trace_standing_cut` | trace | The rule is a standing cut, not a timing rule | mean g at or above 0.8 | holds — mean g 0.20; a constant accounts for 73% of its sum of squares | mean_g_LQD 0.17, mean_g_HYG 0.16, mean_g_EMB 0.18, mean_g_TIP 0.29, below_half_LQD 0.99, below_half_HYG 0.96, below_half_EMB 0.97, below_half_TIP 0.92, mean_g 0.2, constant_share 0.73 |
| `returns_paid_for_stress` | returns | For the stress they carry the four pay no more than stocks or Treasuries | median of the four above SPY by a quarter or more | holds — four median 0.096, SPY 0.157; with spring 2020 also out of S: 0.096 against 0.157 | return_over_S_LQD 0.085, return_over_S_HYG 0.095, return_over_S_EMB 0.097, return_over_S_TIP 0.103, return_over_S_SPY 0.157, return_over_S_IEF 0.118, return_over_S_GLD 0.162, sharpe_LQD 0.4, sharpe_HYG 0.45, sharpe_EMB 0.45, sharpe_TIP 0.31, sharpe_SPY 0.61, sharpe_IEF 0.22, sharpe_GLD 0.48 |
| `fail_first_run` | failure:vol_spike | A fund's first run finds nothing in its memory | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。S known on 2008-08-29 was 9% to 58% of what came | S_over_came_LQD 0.19, S_over_came_HYG 0.18, S_over_came_EMB 0.09, S_over_came_TIP 0.58, age_years_LQD 6.1, age_years_HYG 1.4, age_years_EMB 0.7, age_years_TIP 4.8 |
| `fail_rate_shock` | failure:rates_rising | In a rate shock volatility does not jump, so a stress volatility measures the wrong thing | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。median J 0.88 inside against 0.92 outside (average of the four; 28 month-ends inside) | median_J_inside_LQD 0.91, median_J_inside_HYG 0.88, median_J_inside_EMB 0.88, median_J_inside_TIP 0.84, median_J_outside_LQD 0.94, median_J_outside_HYG 0.87, median_J_outside_EMB 0.91, median_J_outside_TIP 0.98 |
| `fail_long_calm` | failure:low_vol | In long calm markets the rule holds the least and gives up the carry for years | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。mean g 0.15 inside low_vol against 0.27 outside; longest run with all four under 0.5: 100 months | mean_g_inside_LQD 0.14, mean_g_inside_HYG 0.1, mean_g_inside_EMB 0.13, mean_g_inside_TIP 0.24, mean_g_outside_LQD 0.23, mean_g_outside_HYG 0.23, mean_g_outside_EMB 0.25, mean_g_outside_TIP 0.36, longest_run_months_all_below_half 100 |
| `fail_backstop` | failure:qe_expanding | When the central bank buys, a run ends sooner and the old peak overstates the risk | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。13 runs inside qe_expanding, 14 outside | runs_inside_qe 13, median_sessions_inside 21, runs_outside_qe 14, median_sessions_outside 21, runs_in_spring_2020 5, median_sessions_spring_2020 60 |
| `coverage` | failure:coverage | The inputs cover the window | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。210 month-ends, 2008-03-31 to 2025-08-29; 206 used for J, 207 for levels | first_S_LQD 2002-10-31, first_S_HYG 2007-07-31, first_S_EMB 2008-03-31, first_S_TIP 2004-03-31 |
| `rest_of_book` | failure:rest_of_book | What fills the space the four leave | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。median over 2008-03-31 on: stock sleeve from 17% to 31% of forecast risk | stock_risk_share_before 0.17, stock_risk_share_after 0.31, cash_after 0.45, cash_before 0.11, forecast_vol_before 0.031, forecast_vol_after 0.018 |
| `overlap_with_gate` | failure:overlap_with_gate | Is anything left for the VIX-curve gate on the same four funds (goal G118) | no refutation condition in the plan (reported) | undecided — 只记录，事先没有写推翻条件。median weight of the four 41% before the rule, 8% after | four_weight_before 0.41, four_weight_after 0.08 |
<!-- eda-checks:end -->

## 3. Standard panels

The charts are on the [exploration page](2026-12-22_IDEA-090_按压力期波动定仓_数据探索.html); every number below is computed by
[stress_vol.py](stress_vol.py).

- **P1 signal and input audit:** 210 month-ends, 2008-03-31 to 2025-08-29. The median of $\sigma_{63}$ is 4.8% to 6.3% a year
  for the four, the stress number $S$ is 19% (TIP) to 50% (HYG), all four peaks were set between 2008-12 and 2009-01 and none
  was beaten since. The median $g$ is 0.13 to 0.25. $g = 1$ only in the months in which the peak was still being set.
- **P4 events, regimes and change over time:** mean $g$ by year is 0.8 to 1.0 in 2008, then 0.1 to 0.5 in every later year.
  16 of 206 month-ends (spring 2020 aside) were followed by a month in which at least one of the four was twice as volatile
  as before; 9 of them had no such jump in SPY, IEF or GLD, and 4 other month-ends had a jump only in the liquid three.
- **P8 redundancy:** rank correlation of $g$ with the two-speed volatility ratio of IDEA-048 is 0.74 to 0.81, with the
  realised-volatility stress state 0.44 to 0.59, with VIX 0.41 to 0.60, and with the recorded book's trend gate on the same
  fund -0.27 to -0.45. Much of what $g$ moves month to month the recorded two-speed ratio already moves.
- **P3 tails:** on the days SPY fell by more than two of its standard deviations, the beta on SPY is 0.39 (LQD), 0.55 (HYG),
  0.52 (EMB) and 0.07 (TIP) against full-sample betas of 0.10, 0.39, 0.21 and -0.03: credit and EM debt add to the stock bet
  in a fall. TIP behaves like a Treasury (tail beta on IEF 1.06, correlation in the worst days 0.59).

## 4. Failure conditions

| condition on the card | proxy | what was found |
|---|---|---|
| the next run is the fund's first | `vol_spike` | Real. On 2008-08-29 the stress number was 9% (EMB) to 58% (TIP) of what came |
| a rate shock | `rates_rising` | The jump ratio is about the same inside and outside (median 0.88 against 0.92): volatility does not jump in a rate shock, so the rule sees nothing special there |
| long calm credit markets | `low_vol` | Real and large: mean $g$ 0.15 inside against 0.27 outside, and 100 months in a row with all four under half their weight |
| the central bank buys | `qe_expanding` | Not visible: runs last a median 21 sessions inside and outside. The five runs of spring 2020 lasted a median 60 |

## 5. Spec choices

None: the recommendation is to close, so no spec is written. What a spec would have carried is in the plan.

## 6. Economic case

**Who** (forced sellers) held: dollar volume in the jump months was 1.5 to 2.2 times its usual level. **Pressure** did not
hold as written: the four do not jump more than liquid assets at the 95th percentile. **Trace** held in part: the worst
quarter covers later months (by construction), a longer credit record would have covered 2008 better, and the rule is a
standing cut; but the recent calm does not mislead more here than elsewhere. **Returns** held: per unit of its stress
number each of the four earned less than SPY. An informed sceptic would accept that bond funds can gap in a run for cash,
and would not accept that this rule is a better way to size them: it is a large permanent underweight set by one quarter of
2008. The sign the thesis predicts: the book with the rule loses less in a run for cash.

## 7. Predictive looks

Predictive looks: 0

A look reads the training period only, to 2021-12-31 (DX52). None was planned and none was run.

## 8. Conclusion

Recommendation: close
Reason: the rule fixed before the data closes the card if the four do not jump more than liquid assets, and their 95th percentile jump ratio is 1.68 against 1.68 (ratio 0.9997, a tie to three decimals; 1.01 with spring 2020), far from the 1.25 expected; the calm-before-the-jump pattern is also no stronger than in SPY or GLD.
Concluded: 2026-12-22
Lead decision: close (lead, 2026-12-22). Recomputed from the raw ETF files: the deciding ratio is 0.9997 (1.675 against 1.676, 206 month-ends) and stays between 0.94 and 1.17 at other percentiles, never near the 1.25 expected, so the line fixed on 2026-12-13 closes the card. The form of the rule weighs more than the tie: with a 2008 peak that a later month's volatility has passed only in March 2020 it keeps about a fifth of the four funds, which is a choice of weight and not a signal. Kept as a risk warning: in the two runs for cash LQD, HYG and EMB moved 7 to 13 times as much in the next month as in the quarter before, and last quarter's volatility cannot show that. How much HYG and EMB the base book should hold is a question for the book, together with IDEA-111; no trial is started here.

## 9. Failure review

*Everything in this section after "Where it failed" was looked at after the run (post hoc). It changes no verdict. It reads
volatility, weights and risk shares only, never a return after a signal.*

### Where it failed

The **pressure** link: `pressure_jump_is_theirs`. The 95th percentile of the jump ratio $J$ (volatility of the next 21
sessions over that of the last 63) has a median of 1.675 over the four and 1.676 over SPY, IEF and GLD. The line was "at or
below the liquid three", and 0.9997 is on it by 0.0003. The line that matters less for the verdict and more for the idea is
the expected 1.25: no reading comes near it. A second link, `trace_calm_hides_it`, also failed: the rank correlation of
calm with the later jump is -0.28 to -0.33 for the four against -0.35, -0.20 and -0.35 for SPY, IEF and GLD.

The pressure link decided the result.

### Why, in the data

**The median of four hides two groups.** HYG (2.08) and EMB (1.89) jump more than any of the liquid three; LQD (1.46) and
TIP (1.45) jump less than SPY and GLD and about as little as IEF (1.55).

**The 95th percentile measures ordinary bad months, not runs.** It is about the 11th largest of 206 month-ends. A run for
cash happens once or twice in the sample, and one of the two (spring 2020) is left out because the idea came from it.

The month-ends before a run look nothing like the percentile:

| month-end | LQD | HYG | EMB | TIP | SPY | IEF | GLD |
|---|---|---|---|---|---|---|---|
| 2008-08-29 | 8.6 | 6.8 | 8.0 | 1.3 | 2.4 | 1.8 | 2.4 |
| 2020-02-28 (beside, discovery window) | 11.3 | 8.5 | 12.9 | 7.1 | 5.7 | 3.5 | 2.9 |

**The other jump months.** 16 month-ends outside spring 2020 had a jump ($J \ge 2$) in at least one of the four: 2008-08,
2008-09, 2010-04, 2010-10, 2011-05, 2011-07, 2013-05, 2014-11, 2015-11, 2016-10, 2017-02, 2018-01, 2018-09, 2021-01, 2022-02
and 2025-03. In 9 of them none of SPY, IEF or GLD jumped, and in 4 other month-ends only they did (2013-03, 2014-10,
2015-07, 2020-07). Of the 16, HYG jumped in 13, EMB in 8, LQD in 4 and TIP in 3.
The list is picked on the four, so it cannot be used to compare sizes; the 95th percentiles above do that.

**What tells the two apart:** before a run for cash the four's ratios were 7 to 13 against 2 to 6 for the liquid three (TIP
in 2008 the exception, 1.3); in ordinary bad months a jump of 2 to 3 times happens in bonds, stocks and gold alike. On the run side there is **one episode outside the discovery window**, so the data cannot say whether that is a
property of the four or of 2008.

**Why calm does not single them out:** volatility pulls back towards its usual level in every asset, so a quiet quarter is
followed by a relative jump for SPY as much as for LQD.

### Scope comparison

Choices the card fixed by assumption: *which funds* the rule covers, *what* is done with the money taken out (cash) and
*when* (always). The same month-ends for other groups; the book columns apply the same rule to that group and report only
weights and forecast risk (medians over the rebalances from 2008-03).

| scope | p95 of J | over the liquid three | share of month-ends with J ≥ 2 | J at 2008-08-29 | stock share of forecast risk | forecast vol | cash |
|---|---|---|---|---|---|---|---|
| no rule | | | | | 17% | 3.1% | 11% |
| the four (the card) | 1.68 | 1.00 | 3.4% | 7.4 | 31% | 1.8% | 45% |
| HYG and EMB only | 1.98 | 1.18 | 5.1% | 7.4 | 16% | 2.7% | 21% |
| LQD and TIP only | 1.46 | 0.87 | 1.7% | 4.9 | 28% | 2.3% | 34% |
| stock ETFs (SPY IWM EFA EEM EWJ) | 1.68 | 1.00 | 3.5% | 2.4 | 2% | 2.9% | 17% |
| Treasury ETFs (SHY IEF TLT) | 1.55 | 0.92 | 1.1% | 1.9 | 21% | 2.9% | 33% |
| commodity ETFs (GLD SLV USO DBA GSG) | 1.68 | 1.00 | 1.9% | 1.5 | 17% | 2.9% | 15% |

HYG and EMB are the two that jump more than liquid assets in ordinary months (1.18, still under 1.25). Cutting LQD and TIP,
which hold most of the four funds' weight, is what pushes the stock share of risk from 17% to about 30%.

The other two choices cannot be compared here. *Cash against another use of the money* and *always against only in an
alarm* differ in what the resized book returns, which the plan excludes without a recorded test. An alarm for the same four
funds was tried as its own idea (IDEA-089, the VIX-curve gate) and was not kept.

### What to add

1. **Treat HYG and EMB as stock-like risk in the base book, decided as a weight** (ranked first; rough prior that it lowers
   the book's loss in a fall without costing much Sharpe: under even odds). Mechanism: in a fall their beta on SPY rises
   from 0.39 and 0.21 to 0.55 and 0.52. What changes: the credit and EM-debt sleeve's risk budget, not a volatility rule. Who
   pays: whoever wants to be able to leave a bond fund any day. Data: the lake is enough. It is a design choice of the book and
   a trial of the book, not of this card.
2. **The claim about runs for cash needs more runs** (ranked second; no prior). Mechanism as on the card. What changes: the
   check reads the months of runs, not a percentile of all months. Data needed: daily histories of high yield and EM debt
   through 1998 and 2002, which the lake does not hold; mutual-fund NAVs exist but are priced from models and would understate
   the jump. Nothing is downloaded or substituted here.
3. **Not recommended: a stress number that fades** (the worst quarter of the last N years). It would undo the standing cut,
   but it is another number chosen after seeing the result, and the history holds one run after 2008 to judge it on.

A better rule would have to (a) keep the cut small in ordinary years, (b) be judged on runs, of which there are too few, and
(c) say something that the recorded two-speed volatility estimate does not already say.
