# EDA — IDEA-068 linked baskets lead the laggard

*2026-12-22 · descriptive data to 2025-09-30; two P7 looks, training period to 2021-12-31 (lake only) · plan:
[eda_plan.md](eda_plan.md), committed 2026-12-02 and amended 2026-12-22, both before any data run · checks:
[checks.py](checks.py) · descriptive part: [survey.py](survey.py) · notebook: [eda.ipynb](eda.ipynb) · page:
[数据探索](2026-12-22_IDEA-068_关联的篮子_数据探索.html)*

**In one paragraph.** A fund and the five funds it moves with most move together on the same day. Over all 77 funds the
5-session correlation is 0.858 against 0.849 daily, a gap of 0.009 where the plan asked for 0.02; in the 40 US funds it
is 0.002. The gap the card rests on did exist, in thinly traded country funds in 2001–2007, and has not been there since
2008. The score's rank IC is positive but weak (+0.022, t 1.66) and no better where fewer people trade. Recommendation:
close.

**What differs from the plan of 2026-12-02** (both said in the amendment, before any data):

1. How long a gap between a fund and its linked set lasts is not measured: its later path is a later return, so it would
   be a counted look.
2. No pass chance (DX165).

**One thing the amendment got wrong.** It warned that choosing the linked set on the same 252 sessions as the measure
would hide a gap. With the set chosen on the year before, the gap is smaller (0.006), not larger.

## 1. Economic logic

Someone who holds only a Korea fund or only an insurance fund watches that fund. News shared with other markets or
industries shows first where more people look, and reaches the neglected fund days or weeks later. If so, a fund whose
linked funds rose while it did not is behind, and catches up over the next month. The payer is the holder who reacts
late. It fails when everything moves on one piece of news at once, when the linked set is just the market, when the fund
is heavily traded, and when fast money has taken the delay away.

## 2. Implications: results

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `weekly_correlation_exceeds_daily` | who | A delayed reaction makes the correlation with the linked set build up over a week: 5-session returns correlate more than daily ones, gap 0.02 or more with t of 2 or more | gap <= 0 | undecided — gap +0.0092 (t 2.4); US +0.0021 (t 0.9), countries +0.0152 (t 2.4) | gap 0.00923, t 2.38, month_ends 297, daily_corr 0.849, weekly_corr 0.858, gap_us 0.00213, t_us 0.891, gap_country 0.0152, t_country 2.44, gap_country_no_overlap 0.00565, t_country_no_overlap 1.14, gap_country_part_overlap 0.0191, t_country_part_overlap 2.68, gap_country_same_hours 0.0259, t_country_same_hours 3.16, gap_global_theme 0.00927, t_global_theme 2.64, gap_links_year_before_all 0.00568, t_links_year_before_all 1.69, gap_links_year_before_us -0.00092, t_links_year_before_us -0.511, gap_links_year_before_country 0.0117, t_links_year_before_country 1.99 |
| `own_and_linked_part_ways` | pressure | The linked set's month and the fund's own month part ways enough to rank on: median interquartile range of the difference 2 points or more | median range under 1 point | holds — median range 3.24%; 2 points or more in 97% of months | median_range 0.0324, share_2pp_or_more 0.966, month_ends 297 |
| `links_are_stable` | trace | The linked set is a lasting link: 60% or more of its members are kept after one month | under 40% kept after one month | holds — kept 91% after a month, 63% after a year | kept_1m 0.907, kept_12m 0.629 |
| `p7_score_rank_ic` (P7) | returns | The score ranks next month's total return (P7-1), mean rank IC positive, about 0.015 | mean rank IC <= 0 | holds — mean rank IC +0.0222 (t 1.66), train to 2021-12-31 | ic_mean 0.0222, t 1.66, n 251, nw_lag 1, p_value 0.0481, bh_adjusted_p 0.12, n_family_specs 5, research_clock 2021-12-31, ledger_id 99 |
| `p7_score_rank_ic_less_traded` (P7) | returns | The lead is stronger where fewer traders carry the news across (P7-2): positive and above P7-1 | mean rank IC <= 0 | undecided — mean rank IC +0.0105 (t 0.65); all names +0.0222 | ic_mean 0.0105, t 0.653, n 251, nw_lag 1, p_value 0.257, bh_adjusted_p 0.385, n_family_specs 6, research_clock 2021-12-31, ledger_id 100 |
| `everything_moves_together_in_a_spike` | failure:vol_spike | In a shock every fund moves on the same news: mean pairwise correlation higher by 0.1 or more | not higher inside (difference <= 0) | undecided — correlation 0.59 against 0.56 (18 month-ends); range 3.95% against 3.45% | corr_inside 0.595, corr_outside 0.564, corr_diff 0.0302, corr_n_inside 18, corr_n_outside 279, range_inside 0.0395, range_outside 0.0345 |
| `linked_set_is_the_market_in_high_vol` | failure:high_vol | With correlations high everywhere the linked set is close to the market: its correlation with SPY higher by 0.05 or more | not higher inside (difference <= 0) | undecided — linked set with SPY 0.91 against 0.86 | inside 0.905, outside 0.856, diff 0.0492, n_inside 57, n_outside 240 |
| `liquid_baskets_have_no_lag` | failure:not measurable | For the most-traded funds the delay is gone: their gap smaller than the least-traded third's by 0.02 or more | the most-traded third's gap not smaller (difference <= 0) | undecided — most traded +0.0022, least traded +0.0193 | gap_most_traded 0.00221, gap_least_traded 0.0193, least_minus_most 0.0171 |
| `lag_shrinks_after_2021` | failure:post_2021 | The lag has shrunk: the gap smaller by 0.01 or more after 2021 than before | not smaller after (difference >= 0) | undecided — after +0.0036, before +0.0106 | gap_after 0.00362, gap_before 0.0106, after_minus_before -0.00693, month_ends_after 57 |
<!-- eda-checks:end -->

**Read by the rule fixed in the plan:** the who row neither holds (0.02) nor is refuted (0); the pressure row holds. So
the mechanism is neither "supported" nor "not supported" by the rule's words. P7-1 is above 0, so the card is not
"settled without a trial" either. What follows is a judgement, set out in sections 8 and 9.

**The split fixed in the amendment.** US funds: gap 0.002 (t 0.9). Country and region funds: 0.015 (t 2.4), still under
the line. By the home market's hours: none shared with New York 0.006 (t 1.1), part shared 0.019 (t 2.7), the same hours
0.026 (t 3.2, four funds). Stale prices from closed home markets would make the first group the largest. It is the
smallest.

## 3. Standard panels

**P1, inputs.** 77 funds, 297 month-ends from 2001-01 to 2025-09; 22 funds scored at the first, 70 at the median, 77 at
the last. No duplicate session and no missing return after a fund's first. 426 fund-days with zero volume. Linked sets
hold 5 names; 0.51 near-copies per fund are left out on average. The score is close to unrelated to 12-1 momentum (rank
correlation 0.030), inverse volatility (−0.005), the fund's own month (0.055) and its beta to SPY (0.020); 83% of the
spread of its ranks is in none of the four.

**P2, the same month.** A fund's month against its linked set's month: slope 0.95 to 1.17 by group, R² 0.90 (US style),
0.75 (sectors), 0.73 (industries), 0.72 (countries), 0.59 (global themes). There is no missing half to catch up with.

**P3, tails.** Every group's worst month is March 2020 except the global themes' (October 2008); the worst single fund
month is OIH, −55%. On SPY's big down days the beta to SPY is above the beta on big up days in every group (industries
1.17 against 0.83, countries 1.22 against 1.03).

**P4, events and change over time.** The spread of the gap across funds is widest at the COVID low (8.2%), the 2009 low
(5.9%) and the month of Lehman (5.6%), and narrow in calm months (2.0% in August 2024). In those three months the
5-session correlation is *below* the daily one: a wide gap in a crash is not a late reaction.

| 5-session minus daily correlation | 2001–2007 | 2008–2012 | 2013–2019 | 2020–2025 |
|---|--:|--:|--:|--:|
| all 77 funds | 0.029 | −0.003 | 0.002 | 0.003 |
| US funds | 0.010 | −0.003 | 0.000 | −0.001 |
| country and region funds | 0.051 | −0.006 | −0.001 | 0.008 |
| least traded third | 0.062 | −0.003 | 0.005 | 0.004 |
| most traded third | 0.008 | −0.002 | 0.001 | 0.000 |

The typical country fund traded $2.5m a day in 2001–2007 and $64m to $84m a day since.

**P5, turnover of the score.** Rank correlation of the score with itself one month later 0.019, three months later
0.027: the ranking is new every month.

**P8, redundancy.** See P1: the score is not one of the known traits under another name.

**Who is linked to whom.** Of the links of US sector funds, 65% go to the US style and size funds (RSP, SPY, IWD, IJH);
of the links of industry and theme funds, 56%. Country funds link to country funds (81%). For a US fund the "linked
baskets" are mostly the market.

**States.** Mean pairwise correlation is 0.63 in NBER recessions against 0.56 outside, and 0.65 against 0.54 when SPY's
63-session volatility is above 20%. The spread of one-month returns is 6.7% against 4.3% in recessions. CPI above 3%
changes little (0.575 against 0.564); a rising ten-year yield goes with slightly lower correlation (0.55 against 0.59).

## 4. Failure conditions

Each of the four is "undecided": the direction is the expected one and the size is under the line fixed before the data.

| condition | measured | line |
|---|---|---|
| vol spike: everything moves together | correlation +0.030 | +0.10 |
| high VIX: the linked set is the market | +0.049 | +0.05 |
| heavily traded funds have no lag | 0.017 less than the least traded | 0.02 |
| the lag shrank after 2021 | by 0.007 | by 0.01 |

The fourth row missed the date: the lag was gone from 2008, not from 2021.

## 5. Spec choices

None is made. If the lead wanted a screen: monthly rank over the 77 ETFs, and a ranking that is new every month means
turning over most of the book each time, so costs would have to be in the first read.

## 6. Economic case

The case for the card was that attention is narrow. In ETFs today the same-day move carries the shared news: the fund's
price is set in New York by people who see the other funds' prices. Where a delay did show, the fund barely traded, so
its closing price was an old price as much as a late opinion, and could not have been bought in size.

## 7. Predictive looks

Predictive looks: 2

| look | score | rank IC | t | p (one-sided) | p after BH in `xs_momentum` | ledger row |
|---|---|--:|--:|--:|--:|--:|
| P7-1 | all funds | +0.022 | 1.66 | 0.048 | 0.12 | 99 |
| P7-2 | less-traded half | +0.010 | 0.65 | 0.26 | 0.39 | 100 |

251 month-ends to 2021-11, horizon 21 sessions, Newey-West lag 1 row. P7-1 is above the 0.015 written as the prior and
just below 12-1 momentum's 0.024 on the same funds. P7-2 goes the wrong way for the mechanism. No third look was used.

## 8. Conclusion

Recommendation: close
Reason: the delayed move the card rests on cannot be seen since 2008 (5-session correlation 0.009 above the daily one against a line of 0.02, 0.002 in US funds), and the rank IC of +0.022 (t 1.66) is weaker where fewer people trade.
Concluded: 2026-12-22

The card says a fund catches up with its linked funds over weeks. Since 2008 there is no delay to measure: the two move
together on the day. The part of the history where there was a delay is the part where the funds hardly traded. The
return look is weak, is below the momentum score the screen would have to beat, and is weaker where the mechanism says it
should be stronger.

The case for a screen instead: the score's IC is positive and it overlaps with none of the known traits, so if real it
would add to momentum rather than repeat it. I do not think 1.66 on a mechanism that the same data do not show is enough
for a trial.

Lead decision: close (lead, 2026-12-22). Recomputed from the raw ETF files with separate code: the gap (all funds, US, countries, by period
and by dollar volume), the five other ways to draw a linked set, the lag curve, the life of a link and both looks agree. The card lives on
a delay, and since 2008 there is none: a fund and the funds it moves with take the news the same day. The small rank IC does not follow the
delay either. The recorded P7-1 series split by years (a re-reading of the recorded look, not a new one) is 0.025 (t 1.2) in 2001–2007, when thin funds lagged, 0.045 (t 1.7) in 2008–2012,
when nothing lagged any more, and 0.007 (t 0.3) in 2013–2021. Trading cost is not the reason: about 3 to 5 bp a month for a
book whose longs and shorts add up to its capital, against about 12 bp this IC would be worth before costs. No screen, and so no curve: it
would test a ranking whose reason the data do not show.

## 9. Failure review

### Where it failed

The first link, who: a delayed reaction should make the correlation with the linked set build up over a week. The gap is
0.009 against the line of 0.02, and 0.002 in the US funds. The later links do not repair it: the sets do differ by
enough to rank (3.2% a month) and last (91% kept after a month), but the ranking says little about the next month.

### Why, in the data

- **The news arrives the same day.** For US funds the correlation with the linked set is 0.888 at one session, 0.893 at
  five and 0.885 at twenty-one, with the set chosen before the sessions measured. Country funds: 0.834, 0.843, 0.834, highest at ten sessions (0.852: 0.018 above the daily, just under the line).
- **The linked set of a US fund is mostly the market**, which no one is late to see.
- **The delay belonged to thin funds.** 2001–2007: country funds' correlation with their links rose from 0.776 at
  one session to 0.848 at twenty-one, and the least traded third's gap was 0.062. From 2008 both are flat. Daily volume
  of the typical country fund went up more than 25 times over the same change. A closing price that is an old trade and a late
  opinion look the same in closes, so this cannot separate the two.
- **A wide gap is usually a different sensitivity, not old news.** On 2020-04-30 the insurance fund KIE was up 4.6% over
  the month against 12.7% for its links (USMV, XLB, SPY, IWM, IWN). Insurers and materials do not get the same news.

One exception: the four country funds whose home market keeps New York hours still show 0.024 in 2020–2025 (above the
line in 58% of month-ends), with a correlation that rises to ten sessions and falls back by twenty-one. Four funds are
too few to carry a card over 77.

How many cases: over all funds, one of four periods has a gap (2001–2007) and three do not. The score's IC does not come from those
early years either (lead, 2026-12-22: the recorded P7-1 series split by years, section 8).

### Scope comparison

The choice the card fixed by assumption is how a linked set is drawn. The same funds and sessions, other choices
(5-session minus daily correlation, 2001–2025):

| linked set | all | US | countries |
|---|--:|--:|--:|
| 5 links, near-copies left out (the card) | 0.009 | 0.002 | 0.015 |
| 1 link | 0.012 | 0.005 | 0.019 |
| 10 links | 0.010 | 0.002 | 0.016 |
| 5 links, copies kept | 0.009 | 0.002 | 0.015 |
| 5 links chosen after removing SPY | 0.011 | 0.004 | 0.016 |
| 5 links chosen on the year before | 0.006 | −0.001 | 0.012 |

No choice reaches the line, and none finds anything in the US funds. No return was read under any of them.

### What to add

One hypothesis is left, and it needs data the lake does not hold: links that are economic rather than co-movement
(who sells to whom between industries, who trades with whom between countries), as in the source paper. Such a pair can
share news without moving together the same day, which is exactly what the correlation rule cannot find. It would need
the BEA input-output tables or a trade matrix, and would be a new card in the same family. I would not start it before a
cheaper idea: the paper's effect is in single stocks few people follow, and these are 77 ETFs.
