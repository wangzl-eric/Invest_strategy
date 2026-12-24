# EDA — IDEA-069 calendar seasons repeat across baskets

*2026-12-22 · descriptive data to 2025-09-30; two P7 looks, training period to 2021-12-31 (lake only) · plan:
[eda_plan.md](eda_plan.md), committed 2026-12-02 and amended 2026-12-22, both before any data run · checks:
[checks.py](checks.py) · score and placebo: [season.py](season.py) · descriptive part: [survey.py](survey.py) ·
notebook: [eda.ipynb](eda.ipynb) · page: [数据探索](2026-12-22_IDEA-069_日历季节性_数据探索.html)*

**In one paragraph.** A fund that did better than its own average at this time of year in earlier years does not do
better again. The rank IC of the score against next month's return is −0.015 (t −1.11, 203 month-ends) over 77 equity
funds and −0.035 (t −1.89) over the 26 country and region funds, and it is not positive in any of three sub-periods.
Funds differ by month of the year no more than chance would give (3 of 77 pass 5%), and the score is spread no wider
than the same score built from other months (ratio 0.97). Recommendation: close.

## 1. Economic logic

The card's story: markets carry different risks at different times of year, so whoever holds a market in its risky
season is paid again each year in that season. If so, funds should differ by month, the same-window score should be
spread beyond noise, countries should carry more of it, and it should rank next month. None of the first, second or
fourth is in the data. The third cannot be read either way.

## 2. Implications: results

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** month_effects_beyond_chance (who), calendar_score_beats_placebo (pressure), p7_score_rank_ic (returns), p7_score_rank_ic_countries (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** season_fades_after_2021 (post_2021).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `month_effects_beyond_chance` | who | Baskets differ by month of the year by more than chance (share with p < 0.05 of 10% or more) | share 5% or less | **refuted** — 4% of 77 funds (training period) | funds 77, funds_p_below_005 3, share 0.039 |
| `calendar_score_beats_placebo` | pressure | The score is spread more than the other-month placebo (median ratio 1.1 or more) | median ratio 1.0 or less | **refuted** — ratio 0.97 (as written 1.36, which is 1.41 with no calendar) | median_ratio 0.965, share_above_1 0.446, month_ends 249, median_ratio_as_written 1.36 |
| `countries_carry_more_calendar` | trace | Country funds carry more of the calendar spread than US funds (net 0.2 pp or more, t >= 2) | difference <= 0 | undecided — net +0.04 pp (t 2.1); as written +0.01 pp | net_pp 0.0374, net_t 2.1, as_written_pp 0.0104, as_written_t 0.23, placebo_pp -0.027, month_ends 249 |
| `p7_score_rank_ic` | returns | The score ranks next month's total return across the 77 funds (P7-1, training only) | mean rank IC <= 0 | **refuted** — rank IC -0.0155 (t -1.11) | ic_mean -0.0155, t -1.11, n 203, nw_lag 1, p_value 0.867, bh_adjusted_p 0.925, n_family_specs 16, research_clock 2021-12-31, ledger_id 103 |
| `p7_score_rank_ic_countries` | returns | It is larger among the country and region funds (P7-2, training only) | mean rank IC <= 0 | **refuted** — rank IC -0.0349 (t -1.89) against -0.0155 | ic_mean -0.0349, t -1.89, n 203, nw_lag 1, p_value 0.971, bh_adjusted_p 0.971, n_family_specs 17, research_clock 2021-12-31, ledger_id 104 |
| `crash_swamps_the_season` | failure:equity_bear | In a crash the common move dwarfs the seasonal spread (ratio 20% or more higher inside) | not higher inside | holds — +53% inside equity_bear | inside 3.73, outside 2.44, diff 1.29, months_inside 14, months_outside 234, relative 0.53 |
| `noise_dwarfs_the_season` | failure:high_vol | In high volatility a month's noise dwarfs the seasonal spread (ratio 20% or more higher inside) | not higher inside | holds — +33% inside high_vol | inside 3.23, outside 2.44, diff 0.795, months_inside 41, months_outside 207, relative 0.326 |
| `us_baskets_share_one_calendar` | failure:not measurable | US funds share one calendar: their spread ratio lower than the country funds' by 0.05 or more | the US group's ratio not lower (the condition does not bite) | undecided — US 0.96, countries 0.99 | us 0.958, countries 0.988, us_minus_countries -0.0305 |
| `season_fades_after_2021` | failure:post_2021 | The effect fades once published: median ratio lower after 2021 by 0.05 or more | not lower after (the condition does not bite) | **refuted** — after 0.99, before 0.96 | inside 0.986, outside 0.959, diff 0.0271, months_inside 57, months_outside 192 |
<!-- eda-checks:end -->

**Two rows were corrected before any data run** (amendment in [eda_plan.md](eda_plan.md), shown on made-up prices in
[code_test.py](code_test.py)): as worded, row 2 gives 1.41 with no calendar at all, and row 3 can turn positive only
because country funds are more volatile. The as-written numbers stay beside the judged ones. Rows 2, 3, 8 and 9 compare
with other-month windows, so they cannot see a calendar that is present in every month; the looks can.

## 3. Standard panels

- **P1 signal and input audit:** 77 funds, 1993-02-01 to 2025-09-30, no duplicate session, no missing return after a
  fund's first. 249 month-ends from 2005-01; names scored 22 → 77 once the earlier-month windows exist, median earlier
  years 8 → 20. Cross-sectional spread of the score 1.52 percentage points (placebo 1.61); its autocorrelation is 0.47 at
  one month and 0.74 at twelve. **Drift:** the score steps back in 252 sessions a year, so the window ten years back sits
  a median 4 days from the same calendar date and twenty years back 9 days (95% within 14). Not changed.
- **P4 events, regimes and change over time:** the month-end ratio of score spread to placebo spread has no break in
  its mean (CUSUM 0.51 against 1.36). At the platform's event dates it runs from 0.70 (March 2020) to 1.32 (August 2015),
  with no pattern. Inside NBER recessions, CPI above 3%, SPY realised volatility above 20%, equity bear and VIX above 25
  it stays between 0.95 and 1.04.
- **P8 redundancy:** mean rank correlation with 12-1 momentum −0.012, with beta to SPY −0.005, with inverse volatility
  +0.012. The three together leave 85% of the score unexplained.
- **P5 persistence:** rank autocorrelation −0.09 at one month and 0.88 at twelve (19 of 20 windows are shared).
- **Noise units** (the added descriptive number, no verdict): mean square of the score over its own noise is 0.89,
  placebo 0.91; near 1 means no calendar. With the noise taken from daily volatility times √21, as first coded, it is
  0.72 against 0.74: returns partly reverse within a month, so that yardstick is too large.
- **Heat map** (score by fund and coming month, last twelve month-ends): 2.3% of 924 cells beyond two noise units,
  1.9% on the placebo. The visible stripes are months shared by all funds, which a cross-sectional rank removes.
  Correlation of the full map with one built without the older ten years 0.66, without the recent ten 0.76; overlap
  alone gives 0.71.
- **Calendar facts that are there** (volume and volatility of a month over the fund's average of that year; the median
  of all months is 0.95 for both, not 1, because the ratio is skewed):
  - *Volatility:* in an ordinary year August and December are the quiet months (median 0.89 and 0.88). On average August
    is not calmer: mean 0.97 (standard error 0.06), because 7 of 31 Augusts stood 20% or more above their year's average
    (1998, 2002, 2007, 2011, 2015, 2019, 2024), in 2011, 2015, 2019 and 2024 as the year's most volatile month.
    December's mean is 0.93 (standard error 0.04).
  - *Dollar volume:* thinner in July and August either way (mean 0.92 and 0.90; median 0.88 and 0.86), in all three
    groups.
  - *Payouts:* US funds pay quarterly, country funds mostly in June (90 bp) and December (148 bp). The total return
    already holds them.

## 4. Failure conditions

| condition | proxy | found | note |
|---|---|---|---|
| a crash swamps the season | `equity_bear` | yes | next-month spread over score spread 53% higher inside (14 month-ends) |
| noise dwarfs the season | `high_vol` | yes | 33% higher inside (41 month-ends) |
| US baskets share one calendar | not measurable | undecided | ratio 0.96 US, 0.99 countries |
| the effect fades after publication | `post_2021` | no | ratio 0.99 after, 0.96 before |

The first two say stress would hide a season if there were one. They do not show one.

## 5. Spec choices

None. No spec is written. Had there been one: the 77 funds of the theme pool, monthly, horizon 21 sessions, score
unchanged from IDEA-056.

## 6. Economic case

Nobody can be named as paying, because the thing to be paid for is not in this data. An informed sceptic would not call
the idea supported: funds do not differ by month beyond chance, and the score does not rank. That is a statement about
these funds with 5 to 20 earlier years, not about seasonality in longer or wider data. Sign the thesis predicted:
positive. Read: not positive.

## 7. Predictive looks

Predictive looks: 2

| look | funds | rank IC | t | p (one-sided) | p after BH in `flow_positioning` | ledger row |
|---|---|--:|--:|--:|--:|--:|
| P7-1 | 77 | −0.0155 | −1.11 | 0.87 | 0.93 | 103 |
| P7-2 | 26 countries and regions | −0.0349 | −1.89 | 0.97 | 0.97 | 104 |

203 month-ends to 2021-11, horizon 21 sessions, Newey-West lag 1 row. The recorded P7-1 series taken apart once, as the
amendment declared: 2005–2012 −0.015 (t −0.67, 96 months), 2013–2016 −0.012 (t −0.47, 48), 2017–2021 −0.020 (t −0.79,
59). 12-1 momentum on the same funds is about +0.024. No third look and no other read of a later return.

## 8. Conclusion

Recommendation: close
Reason: the score does not rank next month (rank IC −0.015 over 77 funds, −0.035 over countries, not positive in any sub-period) and funds differ by month no more than by chance
Concluded: 2026-12-22

The plan said in advance that a rank IC at or below zero settles the card without a trial. It is below zero, and the two
earlier links agree with it. **No curve** was drawn: no strategy was formed, and the plan forbids one.

The negative number among country funds (t −1.89) is not a hypothesis. It was found by looking, it is not significant on
a two-sided test, and no mechanism on the card predicts it.

Lead decision: close (lead, 2026-12-22). Recomputed from the raw ETF files with separate code: both looks, the three sub-periods, the
spread of the score against the shifted windows, the month test, the size of a month's noise and the payouts agree with the page.
The first look is not above zero, and the plan said before any data that this settles the card: no trial and no curve. The reason is
length: after 15 years a fund's average for one month still carries an error of about 1.8 points, and the funds differ by 1.5.

## 9. Failure review

### Where it failed

The last link, returns: P7-1 gives −0.0155 where the line was zero. That decides the result. Two earlier links failed as
well: **who** (3 of 77 funds, 4%, pass the test that months differ, against 5% or less for refuted) and **pressure** (the
score is spread 0.97 times the placebo, against 1.0 or less for refuted).

### Why, in the data

The cases of a ranking score are its periods and groups. None is on the other side:

| case | read |
|---|---|
| 2005–2012, 2013–2016, 2017–2021 | rank IC −0.015, −0.012, −0.020 |
| 26 country and region funds | −0.035 |
| recessions, high inflation, high volatility, bear market | score spread 0.95 to 1.04 times the placebo |
| 2022 to 2025-09 (description only) | ratio 0.99; the score is not paired with a return |

Why: the history is too short for the size of the thing. A fund's monthly return has a standard deviation of about 6.8%,
so a mean over 15 years of one month still has an error near 1.8 percentage points. The whole cross-sectional spread of
the score is 1.5 points. What the score ranks is mostly that error, which does not repeat.

### Scope comparison

| scope | rank IC | t | period |
|---|--:|--:|---|
| 77 equity funds (chosen) | −0.015 | −1.11 | 2005 to 2021 |
| 26 country and region funds | −0.035 | −1.89 | 2005 to 2021 |
| 12 US size, style and region funds (IDEA-056, ledger row 26) | +0.016 | 0.85 | to 2025-03, another period |

The horizon (21 sessions) and the window (same date in earlier years) were fixed by the source and are not compared:
each other choice would be a new look.

### What to add

No refined hypothesis is worth a card now.

1. A market-wide month effect (the stripes in the heat map) is a different idea: one series, about 30 observations per
   month since 1993. These data cannot settle it.
2. A much longer index history would cut the error of a month's mean: three times the years, about 1.7 times less noise.
   It is not in the lake.
3. The source's effect is strongest in single stocks. The lake holds no stock cross-section.
