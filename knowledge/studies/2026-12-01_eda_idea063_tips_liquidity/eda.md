# EDA — IDEA-063 TIPS liquidity premium reverts

*2026-12-01 (research autopilot run 24 am) · data to 2025-09-30 (lake only; FRED `T10YIE`, `DFII10`,
`DGS10`, `EXPINF10YR`, `VIXCLS`; ETF bars TIP, IEF, USO; 2004-01 →, 261 month-ends) · plan:
[eda_plan.md](eda_plan.md), committed and pushed before any data run · notebook:
[eda.ipynb](eda.ipynb) · descriptive only, no P7 look.*
*`DFII10` and `EXPINF10YR` await their sign-off (ingested 2026-11-30, verification WARN, no FAIL):
every number below that uses them is **provisional**.*

*2026-12-22 (G268): the two series were signed off on 2026-12-01 (data ledger: WARN, no FAIL, research lead under DX44),
so the numbers are no longer provisional. The text above is left as written.*

**In one line.** The liquidity discount on TIPS is real but rare: in 20 years the breakeven fell
because TIPS were being sold in exactly two episodes (2008-09 and March 2020). Every other cheap
month was the nominal yield falling, and half of all cheap months sit in the 2014-16 oil slide in
calm markets. A low breakeven is therefore not a liquidity signal, and two episodes cannot carry a
trial. The card stays closed, now on evidence instead of on missing data.

## 1. Economic logic

The card's chain: in a funding squeeze, holders who must raise cash sell the bond that is harder to
sell (TIPS); dealers with full balance sheets take it only at a discount; the breakeven drops below
expected inflation; the unlevered holder who waits earns the gap as it closes.

What the data showed, link by link:

- **Who (funding stress) — partly.** Days with the liquidity part $L$ well above its norm are
  1.7 times as likely to be high-VIX days and 2.7 times as likely to be vol-spike days. That is
  below the 2.0 the plan asked for, and by month only 9 of 38 high-$L$ months are high-VIX
  months. Stress makes TIPS cheap, but most cheap months are not stress months.
- **Pressure (TIPS being sold) — in two episodes only.** In the worst 21-session window of the
  2008 episode the real yield **rose 0.93 pp** while the nominal yield fell 0.12 pp; in March 2020
  it rose 0.71 pp while the nominal yield fell 0.44 pp. That is the forced selling the thesis
  names. In the other four episodes (2010, 2011, 2014-16, 2019) the real yield fell or did not
  move: the breakeven dropped because the nominal yield dropped. Pooled over the 5% of days with
  the largest breakeven falls, 26% of the fall came from the real yield.

  ![Which yield moved](eda_assets/pressure_yield_split.png)

- **Trace ($L$ moves with stress, not oil) — mixed.** Month to month, $L$ rises 5.1 bp for a
  one-sd rise in VIX ($t$ 4.5) and 4.8 bp for a one-sd fall in oil ($t$ −3.2): the two matter
  equally. In levels, only oil matters ($t$ −4.0; VIX $t$ 0.05). Since 2015 the VIX loading in
  levels is negative.
- **Returns — the instrument works, the clock is short.** TIP minus IEF moves −6.8% per pp of
  $L$ in the same month ($t$ −12.8, $R^2$ 0.76), so the pair does carry the liquidity part, and
  a 50 bp rise in yields moves the pair by only 0.19%. But the discount closes fast when it is a
  squeeze: the $L$ gap was back to normal 5 months after its 2008 peak and 1 month after its
  March 2020 peak. The one long episode (2014-16, 24 months back to normal) is the oil one.

  ![Breakeven, expectation and episodes](eda_assets/p4_breakeven_liquidity.png)

**Reading.** The mechanism is a risk premium for supplying liquidity in a squeeze, and it shows up
when it should. But it is an event, not a state: two squeezes in 20 years, 18 of 48 cheap months.
The other 30 cheap months are a slow fall in the nominal yield, mostly oil-driven, where the model
expectation barely moved (−0.17 pp over 2014-16) and the breakeven stayed low for two years
without a forced seller in sight. That gap may be an inflation risk premium turning negative or
honest news the model is slow to see; either way nobody is paying a patient holder to wait. By the
plan's fixed reading the mechanism is neither supported (who, pressure and trace are all
undecided) nor refuted.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** cheap_months_mostly_oil (inflation_news), fed_buying_removes_the_discount (qe_expanding).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `cheap_days_are_stress_days` | who | TIPS are cheap when funding is scarce | lift below 1.2 for `high_vol` on the $L$-gap days | undecided — high_vol is 1.7 times as common on high-L days | n_cheap_days 1025, n_high_l_days 827, base_vol_spike 0.0702, lift_cheap_vol_spike 1.79, lift_high_l_vol_spike 2.7, base_high_vol 0.158, lift_cheap_high_vol 2.78, lift_high_l_high_vol 1.69, base_equity_drawdown 0.157, lift_cheap_equity_drawdown 2.57, lift_high_l_equity_drawdown 1.73, high_l_months 38, high_l_months_in_high_vol 9 |
| `real_yield_rises_in_the_fall` | pressure | When the breakeven collapses, it is the TIPS real yield rising, not only the nominal yield falling | the real yield rose in fewer than 2 episodes' worst window, or the pooled share from the real yield is under 20% | undecided — real yield rose in 2 of 6 episodes; 26% of the pooled fall came from the real yield | episodes 6, episodes_real_rose 2, rose_2008_and_2020 True, pooled_days 284, pooled_share_days_real_up 0.574, pooled_share_of_fall_from_real 0.262, pooled_mean_d21_be -0.4, pooled_mean_d21_nom -0.295, pooled_mean_d21_real 0.105 |
| `liquidity_part_tracks_stress_not_oil` | trace | $L$ moves with funding stress, not with oil | VIX $t < 2$ in changes, or oil's standardised loading at least as large as VIX's in both forms | undecided — changes: VIX +0.051 (t 4.5), oil -0.048 (t -3.2) pp per sd | lev_n 225, lev_r2 0.226, lev_b_vix 0.00313, lev_t_vix 0.0506, lev_b_oil -0.205, lev_t_oil -3.98, chg_n 224, chg_r2 0.165, chg_b_vix 0.0512, chg_t_vix 4.54, chg_b_oil -0.0482, chg_t_oil -3.22 |
| `liquidity_part_reverts` | returns | The liquidity part reverts within the holding horizon | 12-month autocorrelation 0.6 or more, or median time to halve over 12 months | undecided — 12-month autocorrelation 0.34; median 1 months to halve | n_months 250, ac_1 0.899, ac_6 0.51, ac_12 0.344, ar1_half_life_months 6.51, median_months_to_halve 1, episodes_never_halved 0 |
| `pair_carries_the_liquidity_part` | returns | TIP minus IEF moves with $L$ in the same window, so the pair can earn the gap | $R^2$ under 0.2 or the loading on $\Delta L$ not negative | holds — -6.8% per pp of L (t -12.8), R2 0.76 | n 260, r2 0.764, b_dL -6.8, t_dL -12.8, b_dE 7.31, t_dE 9.42, b_dNom 0.383, t_dNom 1.17 |
| `cheap_months_mostly_oil` | failure:inflation_news | Many cheap months are honest inflation news (oil collapses), not a liquidity discount | under 25% of cheap months in oil episodes (the failure does not bite). Over 50% settles the card without a trial, as the card says | **refuted** — 2% of cheap months in oil episodes | cheap_months 48, share_oil 0.0208, share_squeeze 0.375, share_other 0.604, episodes {'2008-09-30': 'squeeze (14m)', '2010-05-28': 'other (5m)', '2011-09-30': 'oil (1m)', '2014-10-31': 'other (23m)', '2019-09-30': 'other (1m)', '2020-03-31': 'squeeze (4m)'}, settles_card False |
| `gap_widens_before_it_closes` | failure:vol_spike | In a squeeze the gap keeps widening after it first looks cheap | every squeeze episode peaks in its first month | undecided — 1 of 2 squeeze episodes peak after the first month | squeeze_episodes 2, all_months_to_peak [2, 1, 0, 11, 0, 0], all_peak_over_first [2.3781968427486926, None, None, 2.0917373027692583, 1.0, 1.0], squeeze_late_peak 1, squeeze_late_and_1p5x 1 |
| `duration_mismatch` | failure:rates_rising | A rise in yields moves TIP against IEF even with the breakeven unchanged | 1.5% or more per 50 bp (the mismatch is a first-order risk of the pair) | holds — +0.19% for a 50 bp rise in the nominal yield | b_dNom 0.383, t_dNom 1.17, pct_per_50bp 0.192, pct_per_50bp_in_rates_rising 0.415, n_in_rates_rising 32, pct_per_50bp_outside 0.0955 |
| `fed_buying_removes_the_discount` | failure:qe_expanding | When the Fed is buying, the discount closes from outside | no difference ($\lvert t \rvert < 2$): no evidence the Fed's buying drives the closing | **refuted** — L gap changes by +1.5 bp a month more inside qe_expanding (t 0.6) | diff_all_pp 0.0152, t_all 0.598, n_all 249, qe_months 90, diff_cheap_pp 0.00801, t_cheap 0.083, n_cheap 48 |
<!-- eda-checks:end -->

Notes on reading the table:

- Episodes are runs of cheap month-ends, merged when fewer than three months apart (plan). That
  gives six episodes: 2008-09 (14 months), 2010-05 (5), 2011-09 (1), 2014-10 to 2016-10 (23),
  2019-09 (1), 2020-03 (4). The card's signal-alone check counted seven on a slightly different
  rule (it split 2014-16 in three and had no 2019 month).
- `duration_mismatch`: "holds" means the plan's expectation holds (durations are close, under 1%
  per 50 bp), so this failure condition is small.
- `liquidity_part_reverts`: "months to halve" turned out to be a poor measure, because several
  episodes have an $L$ gap near zero at their peak. The post hoc table below uses months back to
  normal instead.

**Post hoc (seen after the first data run; not primary evidence).**

- *The oil label in the plan was too narrow.* The plan called an episode `oil` only if USO had
  fallen 25% over the 126 sessions to the episode's single worst month. For 2014-16 that month
  (deepest breakeven gap) happened to show −16.5%, so the episode was labelled `other` and the
  check reports 2% of cheap months as oil. Over the episode's whole span USO fell 25% or more in
  52% of its months (worst −56%), VIX averaged 16, and the real yield did not rise. Read that way,
  2014-16 is the oil episode and oil accounts for 24 of 48 cheap months (50%). The pre-committed
  result stands as recorded (**failure not found, 2%**); the 50% is a reading, and it sits at, not
  over, the card's "mostly oil" line. The conclusion below does not rest on it.
- *Months from the peak of the $L$ gap back to within 0.10 pp of its norm:* 2008: 5; 2010: 1;
  2011: 0; 2014-16: 24; 2019: 1; 2020: 1.
- *Stability of the trace regression (P2):* in 2007-2014 VIX leads in both forms (changes $t$ 6.3,
  levels $t$ 2.3); in 2015-2025 the changes loading halves ($t$ 2.5) and the levels loading turns
  negative ($t$ −3.5). The stress link weakened after 2014.

## 3. Standard panels

- **P1 signal and input audit:** all five FRED series and TIP, IEF cover 2004-01-02 to 2025-09-30
  with no interior gaps on trading days; USO from 2006-04-11. No duplicates. `T10YIE` equals
  `DGS10` − `DFII10` to the last digit on every day, so the breakeven has an internal second
  source. `EXPINF10YR` is monthly (320 values, longest unchanged run 23 sessions, as expected) and
  enters with its 30-day lag. `DFII10` has 15 zero-change sentinel hits, none a stale run. Both
  gaps are stationary (ADF $p$ 0.006 and 0.003). The daily change of $L$ has no weekday,
  month-end or quarter-end effect ($\lvert t \rvert < 1.5$).
- **P4 events, regimes and change over time:** event anchors verified on IEF (17 of 20; the three
  misses are equity or geopolitical days with no bond move) and TIP. The $L$ gap averages +0.19 pp
  inside `vol_spike` against −0.04 outside, +0.16 inside `equity_drawdown`, and −0.21 inside
  `qe_expanding` against +0.08 outside. Mean breaks at 2009-10, 2013-08 and 2017-09; CUSUM $p$
  0.09.
- **P8 redundancy:** the $L$ gap is mostly the sketch signal relabelled: correlation with the
  breakeven gap −0.72 in levels and −0.83 in changes, as the plan warned (the model expectation is
  smooth). With VIX, oil, the 63-session nominal change and the real yield added, $R^2$ is 0.68.
  The free expectation series does not give a clean liquidity split.
- **P2 linear relation:** the pair's loading on $\Delta L$ is stable (60-month rolling beta between
  −6.9 and −3.6, median −5.5); the trace regression is not (post hoc note above).
- **P3, P5, P6:** not used (reasons in the plan).

## 4. Failure conditions

| condition | proxy | found? | evidence |
|---|---|---|---|
| the breakeven falls on honest inflation news (oil) | none in `regimes.py`; USO 126-session return | **not by the plan's rule (2%); yes on a whole-episode reading (50%, post hoc)** | 2014-16: 23 cheap months, real yield flat, VIX 16, USO down 25% or more in half the months |
| the squeeze deepens before it closes | `vol_spike` | **yes in 2008, no in 2020** | 2008: the $L$ gap peaked 2 months after the first cheap month at 2.4 times its first value; 2020: peak in the first month |
| duration mismatch when yields rise | `rates_rising` | **small** | +0.19% on the pair per 50 bp ($t$ 1.2); +0.42% inside `rates_rising` (32 months) |
| the Fed buys TIPS and closes the discount | `qe_expanding` | **no evidence** | monthly change of the $L$ gap differs by +1.5 bp inside ($t$ 0.6); the *level* is lower inside (−0.21 against +0.08), which may only reflect when QE happens |

## 5. Spec choices

None: this EDA does not lead to a spec. If the card is ever reopened, the evidence says:

- the trigger must be the **real yield rising while the breakeven falls in high VIX** (the
  2008 and 2020 pattern), not a low breakeven;
- the signal must be daily or weekly: in March 2020 the discount peaked and was gone within a
  month, which a month-end rule sees only at its peak;
- the holding period is one to five months, not twelve;
- TIP against IEF is the right pair (−6.8% per pp of $L$, duration mismatch small).

## 6. Prior and power

*2026-12-22 (G268): superseded by DX165. The computed chance of a pass and the 20% line are abolished; what follows is
the record of 2026-12-01 and no longer a reason for anything.*

The card's prior counted about six independent episodes and an expected $t$ of about 1.2. The EDA
cuts the count to **two** episodes in which the mechanism was at work (2008-09, 2020), with the
payoff concentrated in 2008. No test on two events can clear a family bar near $t$ 2.5 in
`rates_curve`; the chance of a pass is well under the 20% needed to spend a trial, and a pass would
be 2008 alone. No pass probability is put on file because no spec is written.

One-sign check: not relevant (the gate switches between two bonds of similar duration).

## 7. Predictive looks

Predictive looks: 0

(None declared: about six episodes cannot decide anything, and a counted look would add a trial
to family `rates_curve`.)

## Verdict on the card

IDEA-063 stays **closed at triage, no trial**, now for a measured reason: the liquidity discount
exists only in rare squeezes (two in 20 years), and the card's signal, a low breakeven, mostly
marks falling nominal yields. What would reopen it: TIPS trading volume or dealer positions (New
York Fed primary-dealer statistics, still not in the lake) to date forced selling directly, and a
way to hold a squeeze-only trade as a small risk sleeve rather than an alpha test.

## 8. Conclusion

Written 2026-12-22 (G268), after the descriptive part was finished.

The descriptive part asked for by DX178 ([survey.py](survey.py), [survey_results.json](survey_results.json), the Chinese page
[2026-12-22_IDEA-063_通胀保值债_数据探索.html](2026-12-22_IDEA-063_通胀保值债_数据探索.html)). Data to 2025-09-30; yields and CPI on the day
they describe; nothing about a fund's return after a cheap month is computed. Predictive looks: 0.

- **What TIP's year depends on.** Across the 21 full years 2004-2024, TIP's return has a correlation of -0.95 with the
  year's change in the real yield and -0.05 with the year's CPI inflation. 2022: CPI +6.4%, TIP -12.2% (real yield
  +2.62 points, worth -18.4%; the rest +6.2%). Against nominal Treasuries it still did better in the two high-inflation
  years: IEF -3.3% (2021, TIP +5.7%) and -15.2% (2022). Added by the lead: the -0.05 leans on one year (+0.34 without
  2022), and what follows inflation is the gap to nominal Treasuries (TIP minus IEF with CPI: +0.59, +0.51 without 2008).
  TIP returned less than CPI inflation in 8 of the 21 years.
- **The inflation money** is paid monthly and late: the fund's payout correlates 0.57 with the CPI change three months
  before (IEF 0.07). 86 of 261 months pay next to nothing, 56 of them January to March.
- **Tails.** TIP minus IEF: daily excess kurtosis 15.1 with 2008-09..12 and 2020-03 in, 2.9 without them; monthly skew
  -1.20 and +0.15. The left tail is the two squeezes.
- **Against shares.** On the 145 days SPY fell more than two standard deviations, TIP's beta is +0.04 (t 0.7) and IEF's
  -0.11 (t -3.0). Mean return on those days: TIP +0.10% (up on 59% of them), IEF +0.46% (up on 81%).
- **Breakeven and inflation.** One point of past-year CPI inflation goes with 12.6 bp of ten-year breakeven (4.0 bp in
  2022-2025). On CPI days the breakeven moves 3.1 bp against 2.3 bp on days without a release; on scheduled FOMC and
  payroll days the real yield moves 5.4 and 5.2 bp against 3.6.
- **A shared exposure.** Per point of real yield in the same month, 2022 to 2025-09: SPY -11.6% (2014-2021: -2.8, t -1.5),
  EEM -11.1, HYG -7.1, TIP -6.5, GLD -6.3, IEF -7.9, TLT -14.1. Without 2022 (from 2023-01) SPY is still -8.9 (t -4.0).
  Forty-five months, same-month, not a forecast. In 2022 SPY (-18.2%), HYG (-11.0%), IEF (-15.2%) and TIP (-12.2%) fell
  together; GLD did not (-0.8%), the two yields explain only a fifth of its months (R² 0.19).

Against the lead's quick run: all equal within rounding. Two numbers differ in the last digit because of the start
date (lag-3 payout correlation 0.572 from 2004 and 0.575 from 2005; FOMC real-yield move 5.44 from 2003 and 5.48 from
2004), and "other days" here means days with none of the three releases (3.60 bp), not all non-FOMC days (3.69).

**Recommendation (researcher): keep the card closed, no trial.** What the card wants to be paid for is taking a
hard-to-sell bond off somebody who must raise cash. That happens in a squeeze, twice in 22 years, and mostly in 2008.
The card's signal, a low breakeven, mostly marks a falling nominal yield, when no sign of forced selling is seen (who
sold is not in the data), so nobody can be named who pays the patient holder. Two events cannot tell luck from a rule. Two facts are worth keeping for the base book: TIPS
do not assure a return above one year's inflation and are no help in a share crash, and the real yield has been a shared exposure
of several of its asset classes since 2022.

Recommendation: close
Reason: the pressure link holds in only 2 of the 6 cheap stretches (26% of the pooled fall from the real yield, 40% asked), so the signal mostly marks a falling nominal yield; the real forced selling happened twice, which cannot tell a rule from luck.
Concluded: 2026-12-22
Lead decision: close (lead, 2026-12-22). Recomputed from the raw FRED and ETF files with separate code: the calendar years, the six
cheap stretches, both squeezes, the distributions and the loadings agree with the page. The card's signal measures the wrong thing: in four
of the six cheap stretches the nominal yield fell and no sign of forced selling is seen (who sold is not in the data), and the two real squeezes (2008-09, 2020-03) are the same two runs
for cash in which other slow bond funds jumped. Fixed before the data: no read of what TIP did after a cheap month, so no screen and no
curve. Not checked, because the lake does not hold it: who sold, and the funds' discount to net asset value.

## 9. Failure review

### Where it failed

The "pressure" link: when the breakeven is low, TIPS should be being sold (the real yield rising). That was so in 2 of
the 6 cheap stretches, and the pooled share of the breakeven's fall that came from the real yield was 26%, below the
40% the plan asked for (the row is recorded as undecided, not refuted). This decides the result, because the other links are read through the same signal.

### Why, in the data

Two groups of cheap stretches, two against four:

| stretch | cheap months | real yield in the steepest 21 sessions | share of its months in high volatility | kind |
|---|--:|--:|--:|---|
| 2008-09 | 14 | +0.93 | 86% | forced selling |
| 2020-03 | 4 | +0.71 | 100% | forced selling |
| 2010-05 | 5 | -0.13 | 60% | nominal yield fell |
| 2011-09 | 1 | -0.19 | 100% | nominal yield fell |
| 2014-10 | 23 | 0.00 | 12% | oil slide, calm |
| 2019-09 | 1 | -0.35 | 0% | nominal yield fell |

Stress does not separate them (2010 and 2011 were stressed too); the direction of the real yield does. In a flight to
quality the nominal yield falls and the breakeven falls with it, without anybody dumping TIPS.

### Scope comparison

| choice fixed by the card | chosen | alternative not picked | same events, what each catches (same-time only; later returns not read) |
|---|---|---|---|
| trigger | breakeven 0.30 points under its five-year median | real yield up while the breakeven falls, in high volatility | chosen: six stretches, 48 month-ends, four of them without selling; alternative: 2008 and 2020 only |
| what is bought | TIP against IEF | TIP alone | against IEF the same-month link to the liquidity part is R² 0.76; TIP alone is driven by the real yield (beta -6.5 to -7.3 per point) |
| how often | month-end | daily | in March 2020 the discount peaked and closed within a month; a month-end trigger sees only the peak |

### What to add

One next hypothesis, not ready to test: a squeeze trigger on daily data (real yield up, breakeven down, high
volatility), holding one to five months, as a small risk sleeve. Its payer is the forced seller; its data would be New
York Fed primary-dealer TIPS positions and volumes, to see the selling itself. With two events in the lake's history it
cannot be told from luck, so no new card is proposed.
