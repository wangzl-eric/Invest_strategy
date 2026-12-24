# EDA — IDEA-099 Easing-state steepener, 3 months against 10 years

*2026-12-23 · goal G279, exploration agent idea099 · FRED only, Treasury yields 1993-01 to 2021-12, the funds rate from 1954 · no P7 look released, none run ·
plan: [eda_plan.md](eda_plan.md), committed before any data (26f7d366) · notebook: [eda.ipynb](eda.ipynb) ·
page (Chinese): [2026-12-23_IDEA-099_降息做陡曲线_数据探索.html](2026-12-23_IDEA-099_降息做陡曲线_数据探索.html)*

Unit throughout: **points of slope**. 1.00 is what a DV01-neutral steepener earns when the curve steepens by one percentage point.
Held at a constant 3 months and 10 years, financed at the funds rate; no trading costs, no roll-down, no convexity.

**Which years are clean.**

| years | state |
|---|---|
| 1962-1969 | unread for this question (IDEA-103 read the 10-year's level). Not opened here |
| 1970-1992 | Treasury yields reserved (RES-001). Not opened |
| 1993-2021 | used: IDEA-097 read 2s10s in the same state, and the card was written from its results. Described here; confirms nothing |
| 2022-01 to 2025-09 | the card's holdout. Not opened here, but the Treasury exploration of 2026-12-22 already drew the 10-year minus 3-month spread for these years |
| from 2025-10 | closed for everybody |

## 1. Economic logic

The card says: front-end rates price too few cuts, so whoever owns the front end when the Fed eases is paid. The data split that sentence in two.
The curve does steepen, through the short rate, and most of it is still ahead when the state is known. But a 3-month bill is not
a cheap way to own the front end: it already trades below the overnight rate it must be financed at, by 0.17 points on average
(bills are collateral and cash-like, and holders pay for that), and at 3 months of maturity each 0.25 points of that gap costs a full point of slope a year.
How firm that is: the cut quarters of 1995-98 (5 of 5 negative) decide the median; from 2001 on 8 of 14 are positive (median +0.09, mean −0.05), and a
funding rate 0.11 points lower turns the whole median positive. So the data do not support an underpriced bill, and do not rule one out after 2001.
What the card adds to its parent is the 3-month front leg in place of the 2-year one, and that change makes the trade worse at equal volatility
unless funding was about 0.3 points cheaper than the funds rate (section 9). Much of that is arithmetic: the same funding gap is divided by a quarter of a year of duration instead of two.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** bill_prices_too_few_cuts (pressure).
> **Failure rows refuted by their own line (read each row for which way it was asked):** inflation_lifts_long_end (high_inflation).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `front_follows_policy` | who | the 3-month rate moves with the policy rate, the 10-year much less | the 10-year's slope coefficient on the funds rate is at least the 3-month's | holds — monthly changes, five-session means | y3 {'beta': 0.51, 'se': 0.09, 'r2': 0.31, 'n': 347}, y2 {'beta': 0.3, 'se': 0.07, 'r2': 0.08, 'n': 347}, y10 {'beta': 0.08, 'se': 0.06, 'r2': 0.0, 'n': 347} |
| `bill_prices_too_few_cuts` | pressure | in quarters when the Fed cut, the bill bought at the start yielded more than overnight money cost | the median in cut quarters is zero or less | **refuted** — same-quarter fact, sorted by what the Fed did in the quarter | cut {'n': 20, 'median': -0.087, 'mean': -0.144, 'share_positive': 0.4}, quiet {'n': 52, 'median': -0.055, 'mean': -0.08, 'share_positive': 0.17}, hike {'n': 31, 'median': -0.271, 'mean': -0.285, 'share_positive': 0.0}, all {'n': 115, 'median': -0.099, 'mean': -0.171, 'share_positive': 0.15}, per_point_of_cut 0.13, break_even_cut 1.38, cut_quarters {'1993Q4': [-0.34, -0.06], '1995Q4': [-1.1, -0.46], '1997Q3': [-0.22, -0.45], '1998Q3': [-0.2, -0.54], '1998Q4': [-1.11, -0.59], '1999Q4': [-0.6, -0.55], '2000Q4': [-0.7, -0.39], '2001Q1': [-0.69, 0.18], '2001Q2': [-1.33, -0.11], '2001Q3': [-0.98, 0.09], '2001Q4': [-1.26, 0.23], '2002Q4': [-0.6, 0.1], '2007Q3': [-0.57, -0.38], '2007Q4': [-0.86, -0.78], '2008Q1': [-1.64, 0.13], '2008Q3': [-0.73, -0.07], '2008Q4': [-1.26, 0.4], '2019Q3': [-0.54, -0.11], '2019Q4': [-0.3, 0.2], '2020Q1': [-1.46, 0.27]} |
| `state_sees_the_cycles` | trace | the 0.75-point rule switches on in the easing cycles | the state is on in 3 or fewer of the 5 cycles since 1993 | holds — first month-end on, number of month-ends on | trigger 0.50, daily funds rate {'1995-96': None, '1998': ['1998-11', 5], '2001-03': ['2001-01', 19], '2007-08': ['2007-11', 18], '2019-20': ['2019-09', 12]}, trigger 0.50, five-session funds rate {'1995-96': ['1996-05', 1], '1998': ['1998-11', 5], '2001-03': ['2001-02', 16], '2007-08': ['2007-11', 18], '2019-20': ['2019-09', 12]}, trigger 0.75, daily funds rate {'1995-96': None, '1998': ['1998-11', 3], '2001-03': ['2001-02', 14], '2007-08': ['2007-12', 17], '2019-20': ['2019-11', 9]}, trigger 0.75, five-session funds rate {'1995-96': None, '1998': ['1998-11', 4], '2001-03': ['2001-02', 13], '2007-08': ['2007-12', 16], '2019-20': ['2019-11', 9]}, trigger 1.00, daily funds rate {'1995-96': None, '1998': None, '2001-03': ['2001-02', 14], '2007-08': ['2007-12', 15], '2019-20': ['2020-03', 6]}, trigger 1.00, five-session funds rate {'1995-96': None, '1998': None, '2001-03': ['2001-03', 12], '2007-08': ['2007-12', 15], '2019-20': ['2020-03', 6]}, seen 4, months_on 43 |
| `steepening_left_when_known` | trace | at least half of the low-to-high steepening is still ahead when the state is known | more than half was done in most of the cycles the state saw | holds — low and high are picked with hindsight: what is left is a ceiling | table {'1995-96': {'first_cut': '1995-07-06', 'last_cut': '1996-01-31', 'low': '1995-06-08', 'high': '1996-06-18', 'slope_low': '0.46', 'slope_first_cut': '0.58', 'slope_high': '1.74', 'rise': '1.29', 'short_leg': '0.46', 'long_leg': '0.83', 'known': nan, 'slope_known': nan, 'done_when_known': nan, 'done_before_first_cut': nan, 'months_first_cut_to_known': nan, 'funds_fall_when_known': nan}, '1998': {'first_cut': '1998-09-29', 'last_cut': '1998-11-17', 'low': '1998-09-24', 'high': '1999-06-15', 'slope_low': '0.02', 'slope_first_cut': '0.08', 'slope_high': '1.28', 'rise': '1.26', 'short_leg': '-0.01', 'long_leg': '1.26', 'known': '1998-11-30', 'slope_known': '0.24', 'done_when_known': '0.17', 'done_before_first_cut': '0.04', 'months_first_cut_to_known': '2.0', 'funds_fall_when_known': '0.79'}, '2001-03': {'first_cut': '2001-01-03', 'last_cut': '2003-06-25', 'low': '2000-12-19', 'high': '2004-05-14', 'slope_low': '-0.79', 'slope_first_cut': '-0.73', 'slope_high': '3.78', 'rise': '4.57', 'short_leg': '4.97', 'long_leg': '-0.4', 'known': '2001-02-28', 'slope_known': '0.15', 'done_when_known': '0.21', 'done_before_first_cut': '0.01', 'months_first_cut_to_known': '1.8', 'funds_fall_when_known': '1.07'}, '2007-08': {'first_cut': '2007-09-18', 'last_cut': '2008-12-16', 'low': '2007-03-05', 'high': '2009-06-11', 'slope_low': '-0.59', 'slope_first_cut': '0.42', 'slope_high': '3.7', 'rise': '4.3', 'short_leg': '4.93', 'long_leg': '-0.64', 'known': '2007-12-31', 'slope_known': '0.91', 'done_when_known': '0.35', 'done_before_first_cut': '0.24', 'months_first_cut_to_known': '3.4', 'funds_fall_when_known': '1.25'}, '2019-20': {'first_cut': '2019-07-31', 'last_cut': '2020-03-15', 'low': '2019-09-04', 'high': '2021-03-15', 'slope_low': '-0.5', 'slope_first_cut': '-0.04', 'slope_high': '1.53', 'rise': '2.03', 'short_leg': '1.94', 'long_leg': '0.09', 'known': '2019-11-29', 'slope_known': '0.17', 'done_when_known': '0.33', 'done_before_first_cut': '0.23', 'months_first_cut_to_known': '4.0', 'funds_fall_when_known': '0.84'}}, seen 4, more_than_half_done 0 |
| `short_leg_does_it` | returns | the steepening is the short rate falling, not the 10-year rising | the 10-year's rise is the larger part in 3 or more of the 5 cycles | holds | short_leg_share {'1995-96': 0.36, '1998': -0.01, '2001-03': 1.09, '2007-08': 1.15, '2019-20': 0.96}, long_leg_larger 2 |
| `cost_below_the_steepening` | returns | holding costs less than the steepening usually brings | the median cost over the month-ends with the state on is above 1.35 points a year | holds — negative = cost, points of slope a year, known on the day; roll-down left out | state_on_median {'short_leg': -0.85, 'long_leg': -0.17, 'total': -1.08, 'total_daily_funds': -0.89}, state_on_mean {'short_leg': -1.25, 'long_leg': -0.17, 'total': -1.42, 'total_daily_funds': -1.46}, all_months_median {'short_leg': -0.32, 'long_leg': -0.16, 'total': -0.58, 'total_daily_funds': -0.53}, n_on 43, at_first_known {'1998-11': {'short_leg': -1.6, 'long_leg': 0.02, 'total': -1.57, 'total_daily_funds': -2.7}, '2001-02': {'short_leg': -3.17, 'long_leg': 0.09, 'total': -3.08, 'total_daily_funds': -3.36}, '2007-12': {'short_leg': -2.44, 'long_leg': -0.01, 'total': -2.45, 'total_daily_funds': 0.89}, '2019-11': {'short_leg': 0.05, 'long_leg': -0.02, 'total': 0.02, 'total_daily_funds': -0.01}, '2020-03': {'short_leg': 0.06, 'long_leg': -0.06, 'total': 0.0, 'total_daily_funds': 0.06}}, recorded_steepening 1.35 |
| `zero_bound_pins_front` | failure:zero_rates | at the zero bound the slope moves with the 10-year only | the 3-month rate explains no less of the slope's changes inside zero_rates than outside | holds | inside {'r2_3m': 0.1, 'r2_10y': 0.77, 'n': 106}, outside {'r2_3m': 0.29, 'r2_10y': 0.44, 'n': 241} |
| `long_end_rallies_more` | failure:flight_to_quality | the steepener is partly a short position in bonds | beta on the 10-year above -0.2 and bull flattening in fewer than 10% of cut months | holds — same month | beta_on_10y_equal_vol -0.77, se 0.04, n_months 347, cut_months 41, bull_flattening 11, share 0.27, which ['1994-07', '1994-12', '1997-04', '1998-12', '2000-12', '2001-02', '2001-06', '2001-08', '2008-02', '2008-12', '2019-08'], all_months_flattening_by_10y 0.42 |
| `cuts_already_priced` | failure:cuts_already_priced | in some cycles the bill had priced as much as came | no cycle in which less came than was priced | holds — the bill reaches three months ahead; change of the funds rate, not a return | 1995-96 {'priced_by_bill': 0.75, 'came_in_12m': 0.96}, 1998 {'priced_by_bill': 1.15, 'came_in_12m': 0.22}, 2001-03 {'priced_by_bill': -0.07, 'came_in_12m': 4.02}, 2007-08 {'priced_by_bill': 1.19, 'came_in_12m': 2.9}, 2019-20 {'priced_by_bill': 0.36, 'came_in_12m': 2.3}, less_came ['1998'] |
| `state_ends_late` | failure:hiking_cycle | the state stays on after the last cut and may meet the first hike | no rise of 0.20 or more in the funds rate inside any spell | holds — funds rate only; weekdays as sessions before 1993 | after_last_cut_months {'1995-96': 0, '1998': 2, '2001-03': 0, '2007-08': 4, '2019-20': 5}, spells_since_1993 [{'from': '1995-12', 'to': '1995-12', 'months': 1, 'funds_rose_0.20': ['1996-01']}, {'from': '1996-06', 'to': '1996-06', 'months': 1, 'funds_rose_0.20': ['1996-07']}, {'from': '2001-02', 'to': '2002-02', 'months': 13, 'funds_rose_0.20': []}, {'from': '2007-12', 'to': '2008-06', 'months': 7, 'funds_rose_0.20': []}, {'from': '2008-08', 'to': '2008-08', 'months': 1, 'funds_rose_0.20': []}, {'from': '2008-10', 'to': '2009-03', 'months': 6, 'funds_rose_0.20': []}, {'from': '2019-11', 'to': '2019-12', 'months': 2, 'funds_rose_0.20': []}, {'from': '2020-03', 'to': '2020-08', 'months': 6, 'funds_rose_0.20': []}], spells_1954_2021 43, with_a_rise 25, with_a_rise_since_1993 2, spells_by_decade {'1950s': 1, '1960s': 11, '1970s': 9, '1980s': 9, '1990s': 7, '2000s': 4, '2010s': 1, '2020s': 1} |
| `inflation_lifts_long_end` | failure:high_inflation | with inflation above 3 percent the 10-year rises or falls less in cut months | the 10-year's mean change is not higher in cut months with inflation above 3 percent | **refuted** — same month | above_3 {'n': 14, 'years': [2000, 2001, 2007, 2008], 'y3_mean': -0.38, 'y3_median': -0.34, 'y10_mean': -0.05, 'y10_median': 0.01, 'slope_mean': 0.34, 'slope_median': 0.33}, below_3 {'n': 27, 'years': [1993, 1994, 1995, 1996, 1997, 1998, 1999, 2001, 2002, 2007, 2008, 2019, 2020], 'y3_mean': -0.15, 'y3_median': -0.05, 'y10_mean': -0.03, 'y10_median': 0.02, 'slope_mean': 0.13, 'slope_median': 0.1} |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `bill_in_quarters_with_a_cut` | pressure | the same as bill_prices_too_few_cuts, in quarters with an announced cut instead of a noisy fall in the funds rate | the median in quarters with a cut is zero or less | **refuted** — same quarter; sorted with hindsight by what the Fed did | n 19, median -0.109, mean -0.155, positive 8, funded_result_points_of_yield {'3m': {'mean': 0.12, 'median': 0.03, 'positive': 12}, '2y': {'mean': 0.4, 'median': 0.21, 'positive': 13}, 'short_10y': {'mean': -0.27, 'median': -0.31, 'positive': 7}, '3m10y': {'mean': -0.15, 'median': -0.2, 'positive': 9}, '2s10s': {'mean': 0.13, 'median': 0.14, 'positive': 13}}, split_at_2001 {'1995-98': {'n': 5, 'bill_median': -0.457, 'bill_mean': -0.462, 'bill_positive': 0, 'leg_median': -0.19, 'leg_positive': 1}, '2001-20': {'n': 14, 'bill_median': 0.094, 'bill_mean': -0.045, 'bill_positive': 8, 'leg_median': 0.25, 'leg_positive': 11}, 'all': {'n': 19, 'bill_median': -0.109, 'bill_mean': -0.155, 'bill_positive': 8, 'leg_median': 0.03, 'leg_positive': 12}}, median_turns_positive_if_funding_is_lower_by 0.11 |
| `funded_low_to_high` | returns | between the slope's low and high (hindsight) the funded steepener earns most of the steepening | it earns less than half of the slope's rise in most cycles | **refuted** — whole episodes picked with hindsight, not the card's rule | table {'1995-96': {'years': 1.0, 'slope_rise': 1.29, 'short_leg_fall': 0.46, 'short_leg_paid': -1.06, 'long_leg_paid': 0.64, 'steepener_paid': -0.42, 'slope_2s10s_rise': 0.15, 'steepener_2s10s_paid': 0.17}, '1998': {'years': 0.7, 'slope_rise': 1.26, 'short_leg_fall': -0.01, 'short_leg_paid': -1.45, 'long_leg_paid': 1.33, 'steepener_paid': -0.12, 'slope_2s10s_rise': 0.18, 'steepener_2s10s_paid': 0.06}, '2001-03': {'years': 3.4, 'slope_rise': 4.57, 'short_leg_fall': 4.97, 'short_leg_paid': 2.03, 'long_leg_paid': -1.39, 'steepener_paid': 0.64, 'slope_2s10s_rise': 2.37, 'steepener_2s10s_paid': 2.18}, '2007-08': {'years': 2.3, 'slope_rise': 4.3, 'short_leg_fall': 4.93, 'short_leg_paid': 0.13, 'long_leg_paid': -0.93, 'steepener_paid': -0.8, 'slope_2s10s_rise': 2.6, 'steepener_2s10s_paid': 2.09}, '2019-20': {'years': 1.5, 'slope_rise': 2.03, 'short_leg_fall': 1.94, 'short_leg_paid': 1.75, 'long_leg_paid': 0.07, 'steepener_paid': 1.82, 'slope_2s10s_rise': 1.43, 'steepener_2s10s_paid': 1.35}}, sum {'years': 8.9, 'slope_rise': 13.44, 'short_leg_fall': 12.29, 'short_leg_paid': 1.41, 'long_leg_paid': -0.28, 'steepener_paid': 1.12, 'slope_2s10s_rise': 6.72, 'steepener_2s10s_paid': 5.84}, less_than_half 4, sum_if_funding_0.10_lower 4.61, sum_if_funding_0.25_lower 9.86, sum_if_funded_at_the_bill_rate_itself 11.5, 2s10s_sum_if_funded_at_the_bill_rate 6.9, same_volatility_by_cheaper_funding {'0.00': {'3m10y': {'points': 1.12, 'a_year_at_10_vol': 0.0132, 'always_held_sharpe': -0.98}, '2s10s': {'points': 5.84, 'a_year_at_10_vol': 0.1181, 'always_held_sharpe': -0.09}}, '0.10': {'3m10y': {'points': 4.61, 'a_year_at_10_vol': 0.0544, 'always_held_sharpe': -0.57}, '2s10s': {'points': 6.19, 'a_year_at_10_vol': 0.1252, 'always_held_sharpe': -0.02}}, '0.20': {'3m10y': {'points': 8.11, 'a_year_at_10_vol': 0.0956, 'always_held_sharpe': -0.16}, '2s10s': {'points': 6.55, 'a_year_at_10_vol': 0.1324, 'always_held_sharpe': 0.05}}, '0.25': {'3m10y': {'points': 9.86, 'a_year_at_10_vol': 0.1162, 'always_held_sharpe': 0.05}, '2s10s': {'points': 6.73, 'a_year_at_10_vol': 0.1359, 'always_held_sharpe': 0.09}}, '0.30': {'3m10y': {'points': 11.6, 'a_year_at_10_vol': 0.1368, 'always_held_sharpe': 0.26}, '2s10s': {'points': 6.9, 'a_year_at_10_vol': 0.1395, 'always_held_sharpe': 0.12}}, '0.35': {'3m10y': {'points': 13.35, 'a_year_at_10_vol': 0.1575, 'always_held_sharpe': 0.46}, '2s10s': {'points': 7.08, 'a_year_at_10_vol': 0.1431, 'always_held_sharpe': 0.16}}}, same_volatility_with_rough_roll_down {'3m10y': {'points': 1.97, 'a_year_at_10_vol': 0.0233, 'always_held_sharpe': -0.83}, '2s10s': {'points': 6.69, 'a_year_at_10_vol': 0.1363, 'always_held_sharpe': 0.18}} |
<!-- eda-checks:end -->

**Reading the table.**

- `bill_prices_too_few_cuts` used a fall of 0.20 or more in the funds rate as "the Fed cut". That also caught year-end noise (1993Q4, 1997Q3,
  1999Q4, 2000Q4). With the 19 quarters that had an announced cut (post hoc) the answer is the same: median −0.11 points a year, 8 of 19 positive.
- A constant gap between bills and the funds rate does not explain it: against quiet quarters of the same decade the cut quarters are still
  −0.06 lower at the median (8 of 19 higher). The five quarters of 1995-98 were all over-priced; the eight
  under-priced ones lie in 2001-02, 2008 and 2019-20. Split at 2001 (post hoc): 1995-98 median −0.46, 0 of 5 positive; 2001-20 median +0.09, mean −0.05,
  8 of 14 positive. The result rests on the first group and on the funding proxy: 0.11 points cheaper money makes the median zero.
- Another way to hold the bill, renewed every day at a constant 3 months, broke even in the same quarters: median +0.03, 12 of 19 positive.
- `state_sees_the_cycles` holds at 4 of 5, but 1998 is luck: the cuts were 0.75, the rule needs more than 0.75, and the rate actually
  traded, a little off the target on both dates, gave 0.79. With 0.75 points also cut in 1995-96 the state is off at every month-end; on a weekday calendar it is on at one (1995-12).
- `cost_below_the_steepening` holds on the median (1.08 against 1.35) and not on the mean (1.42). At the first month-end of the 2001 and
  2007 spells the cost was 3.08 and 2.45 points a year.
- `inflation_lifts_long_end`: refuted as planned (−0.05 against −0.03). In the 30 months with an announced cut the 10-year rose 0.06 with
  inflation above 3 percent (10 months, all 2001 and 2007-08) and fell 0.03 otherwise. Undecided.
- Of the 25 spells since 1954 that met a rise in the funds rate, 23 are before 1993, when the funds rate itself was noisy.

## 3. Standard panels

- **P1 signal and input audit:** 7,255 common days, 1993-01-04 to 2021-12-30, longest gap 4 days, no clipping, no sentinel. The
  funds rate differs from its five-session mean by 0.20 points at quarter-ends, 0.07 at other month-ends and 0.05 on other days, which is what decides a
  0.75-point rule in a 0.75-point cycle. The state read at the month-end and ten sessions earlier agrees in 40 of the 45 months in which either is on.
  Monthly slope changes: standard deviation 0.28 points, skew +0.58, excess kurtosis 1.1.
- **P4 events, regimes and change over time:** same-month facts. The slope rose 0.29 points in the 30 months with a cut; the funded steepener
  made 0.09. In hiking months it lost 0.14 (42 months), in all others 0.09 (275). By regime the steepener lost least at the zero
  bound (−0.03 a month) and most with the curve inverted (−0.24, 23 months). CUSUM: no break in the slope's mean change (p 0.77); the steepener's
  p is 0.06, the loss shrinking after 2009 as the gap between bills and the funds rate closed. Event list: on 2008-09-15 the
  slope was 2.42 and the holding cost 4.78 points a year.
- **P8 redundancy:** the state is IDEA-097's P7-2 state, the same rule on the same series. Of its 43 months 26 are NBER recession months (28 exist),
  11 are at the zero bound, none is in `hiking_cycle` or `curve_inverted`. The size of the easing correlates 0.66 with recessions and 0.54 with the credit
  spread; R² on eight known series 0.68. The always-held steepener correlates 0.77 with a short in the 10-year and 0.61 with 2s10s.
- **P2:** funds-rate slope coefficients 0.51 (3-month), 0.30 (2-year), 0.08 (10-year). **P3:** in the 36 months of largest credit-spread widening the
  always-held steepener at 10% volatility lost 1.8% a month on average, 3.0% at the median, against 0.7% in other months: no insurance.
  IDEA-097's figure for 2s10s in the worst tenth of stock months, +0.95% a month, is for another trade, financed at the bill rate. **P5, P6:** not used.

**Always held, 10% volatility over the whole window (scaled after the fact, for display), above financing cost.**

| 1993-2021, 347 months | mean a year | Sharpe | largest fall | mean in the 36 credit-stress months |
|---|---|---|---|---|
| 3 months against 10 years | −9.8% | −0.98 | −95% | −1.8% |
| 2 years against 10 years | −0.9% | −0.09 | −49% | +0.1% |
| short 10-year alone | −4.0% | −0.40 | −77% | −3.4% |

This is the asset, not the card's rule. No return is sorted by the state anywhere in this folder.

## 4. Failure conditions

- **Zero bound** (`zero_rates`): found. Inside it the 3-month rate explains 0.10 of the slope's changes against 0.29 outside.
- **Flight to quality** (not a regime; measured as beta): found and large. Beta on the 10-year at equal volatility −0.77; in the 19 quarters with a
  cut the short 10-year leg lost 0.27 points on average.
- **Cuts already priced** (bill below funds before the first cut against the next 12 months): 1998 only (1.15 points below, 0.22 came). Part of a gap like that is
  the bill's premium and not a forecast, so the test overstates what was priced.
- **State ends late** (`hiking_cycle`): 0 to 5 months after the last cut; no hike met inside a spell since 1993 except in one-month spells made by noise.
- **High inflation** (`high_inflation`): undecided, 10 cut months.
- **Not on the card, and the one that decides:** the short leg is financed above its own yield. Proxy: bill yield minus the funds rate.
- **Left out of the numbers, both ways:** bonds roll down the curve as they age. A rough chord (3 months to 2 years for the front leg, 2 to 10 years for the 10-year)
  adds about 0.27 points a year to the front leg and takes 0.13 from the short 10-year (medians). Over the five episodes the position goes from 1.1 to 2.0.
  The lake has no 1-month or 6-month bill, so the slope at 3 months itself is not measured and the front-leg figure may be low.

## 5. Spec choices

None is proposed. For any later card on this thesis:

- finance both legs at an overnight rate. With the bill rate as the financing rate, as in IDEA-097's construction, the 3-month leg's cost disappears by
  definition and the five episodes show +11.5 points in place of +1.1;
- do not use a trigger equal to the size of a common cycle (0.75);
- read the state on the five-session mean of the funds rate.

## 6. Economic case

Who holds (the short rate follows policy). Trace holds (four of five cycles seen, 17 to 35 percent of the steepening gone by then). Pressure is refuted by the plan's line for
the 3-month bill (with the caveat of section 1), and returns do not follow: from the slope's low to its high, picked with hindsight, the slope rose 13.4
points over five cycles and the funded position made 1.1. A sceptic would say the card mistook a fall in a yield for a profit.
What could change this is the financing rate. Treasury collateral is usually financed below the funds rate, and FRED has no such series before 2018. If
it was 0.10 points lower throughout, the five episodes give 4.6 points, at 0.25 points 9.9. The comparison with a 2-year front leg is sturdier: at equal
volatility the 3-month form is behind at 0.10, 0.20 and 0.25 points cheaper and level at about 0.3.

## 7. Predictive looks

Predictive looks: 0

Three are declared in the plan (P7-1 the steepener after the state, P7-2 the short leg alone, P7-3 the first cut as the trigger), none was released, none was run.

## 8. Conclusion

Recommendation: close
Reason: The card needs the 3-month bill to price too few cuts, and by the plan's line it did not: in the 19 quarters with a cut, bills bought at the start earned 0.11 points a year less than overnight money at the median (0 of 5 positive in 1995-98, 8 of 14 since 2001). From the slope's low to its high in five cycles the curve steepened 13.4 points and the funded trade made 1.1, because the bill leg pays for its own low yield about four times over each year. At equal volatility a 2-year front leg, the parent's form, did better at any funding rate up to about 0.3 points below the funds rate. Scope: the bill form on FRED yields; the futures form named on the card was not tested.
Concluded: 2026-12-23
Lead decision: close (lead, 2026-12-23), for the bill form only. In the 19 quarters with an announced cut the 3-month bill bought at the start earned 0.11 points a year less than overnight money at the median, and between the slope's hindsight low and high the funded steepener kept 1.1 of 13.4 points over five cycles, 1993-2021. At equal volatility a 2-year front leg did better unless funding was about 0.3 points below the funds rate. The futures form was not tested, and no predictive look was run.

## 9. Failure review

### Where it failed

- **The deciding link is pressure.** The line was: the bill bought before a quarter with cuts must yield more than overnight money then
  costs, at the median. Result −0.09 points on the plan's rule (20 quarters) and −0.11 on announced cuts (19 quarters, 8 positive).
- **Returns follow from it** (post hoc): the funded steepener made less than half of the slope's rise in 4 of 5 cycles, and lost money in 3, between
  dates picked with hindsight for the slope (best for the slope, not for the position).
- **Not the trigger.** When the state was known, 17 to 35 percent of the steepening was done. Knowing earlier would not repair the financing cost.

### Why, in the data

| cycle | slope, low to high | short rate fell | bill below funds rate, average | short leg paid | 10-year leg paid | position |
|---|---|---|---|---|---|---|
| 1995-96 | +1.29 | 0.46 | 0.40 | −1.06 | +0.64 | −0.42 |
| 1998 | +1.26 | −0.01 | 0.45 | −1.45 | +1.33 | −0.12 |
| 2001-03 | +4.57 | 4.97 | 0.22 | +2.03 | −1.39 | +0.64 |
| 2007-08 | +4.30 | 4.93 | 0.52 | +0.13 | −0.93 | −0.80 |
| 2019-20 | +2.03 | 1.94 | 0.03 | +1.75 | +0.07 | +1.82 |

- **What separates the good case from the bad is the gap, not the cuts.** 2007-08 had the second-largest fall in the short rate and the worst result:
  bills ran 0.52 points under the funds rate because everybody wanted them. 2019-20 had less than half the fall and the best result:
  the gap was 0.03. One case stands on the good side, 2001-03 in between, three on the bad side.
- **In 1995-96 and 1998 the steepening was not the thesis at all:** the short rate hardly moved (0.46 and −0.01) and the 10-year rose.
- **The long leg does not help.** The 10-year rallied in the two deep cycles and cost 1.39 and 0.93 points.

### Scope comparison

The same five episodes (dates picked on the 3-month to 10-year slope), the same financing, one unit of DV01.

| what is held | the slope or yield moved | the position made | share kept |
|---|---|---|---|
| 3 months against 10 years (the card) | +13.44 | +1.12 | 8% |
| 2 years against 10 years | +6.72 | +5.84 | 87% |
| 3-month leg alone | 12.29 | +1.41 | 11% |
| short 10-year alone | +1.14 | −0.28 | none |
| the card, financed 0.10 points cheaper | +13.44 | +4.61 | 34% |
| the card, financed at the bill rate itself (not possible) | +13.44 | +11.50 | 86% |

Points compare unequal risks: the 3-month form moves 0.95 points a year, the 2-year form 0.55. At the same 10% volatility (whole window, after the fact), mean a year inside the five episodes:

| funding below the funds rate | 3 months against 10 years | 2 years against 10 years |
|---|---|---|
| 0 | 1.3% | 11.8% |
| 0.10 | 5.4% | 12.5% |
| 0.20 | 9.6% | 13.2% |
| 0.30 | 13.7% | 14.0% |
| 0.35 | 15.8% | 14.3% |

Hindsight dates: this ranks the two forms and says nothing about what either would earn.

Triggers, state only: 0.50 points sees the same four cycles, up to two months earlier; 1.00 points sees three, and 2019-20 only in 2020-03.

### What to add

Ranked. Each would be a new card in `rates_curve`, derived after results. None is tested here.

1. **Move the front leg to 2 years and finance it at an overnight rate.** Mechanism: the forecast error may build up over a year or two rather than
   three months, and the same funding gap costs the 2-year leg about an eighth as much per unit of risk. Payer: those who lend at 1 to 2 years on the announced path. Data: in the lake.
   Warning: this is IDEA-097's P7-2 (IC 0.135, 1976-2021, recorded), and FRED's 2-year yield starts in 1976-06, so its whole history is already read.
   New evidence can only come from 2022 on: one cycle, whose slope another exploration has already drawn.
2. **Own the front end through fed funds futures.** They pay the expected minus the realised funds rate, without the bill's premium. Payer: hedgers of floating-rate
   debt who sell protection against fewer cuts. Data: the lake's contracts start in 2010, one easing cycle; earlier years would have to be bought. IDEA-050 read
   the same strip as a signal for bonds and failed, which is a warning.
3. **The other side: be paid the bill premium.** Holding cash in overnight lending instead of bills earned 0.17 points a year more on average, about 0.5 in
   2007-08. Payer: money funds and reserve managers who must hold bills. It is a cash-management choice for the base book, not an alpha.
