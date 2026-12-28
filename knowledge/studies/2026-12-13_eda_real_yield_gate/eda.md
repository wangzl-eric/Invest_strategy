# EDA — IDEA-092: step out of bonds while the real yield jumps

*2026-12-13 · theme rate-shock · plan: [eda_plan.md](eda_plan.md), committed before any
data (a2eee3b4, amended in 01ca9575 and 46418b01) · notebook: [eda.ipynb](eda.ipynb), which rebuilds the saved numbers and
checks them against the files · code: [checks.py](checks.py), [report.py](report.py) · added the same evening: the failure
review and five sandbox runs, section 9, [failure_review.py](failure_review.py), [sandbox.py](sandbox.py)*

*2026-12-28: a side check on the implied volatility of a Treasury bond option was taken out before publication, because its
numbers are exchange data; it changed no conclusion. The payoff split by a spike of the VIX is left out too: one side of it
holds two round trips only.*

**Decided 2026-12-13:** run all of it ("都跑"), in answer to whether IDEA-092's EDA should run now.

The same text with hover and zoom: [report/2026-12-13_IDEA-092_实际利率跳升撤债券_数据探索.html](report/2026-12-13_IDEA-092_实际利率跳升撤债券_数据探索.html) (download it and open it in a browser).

## Summary

### Conclusion

**Close the card. Selling the base book's bonds after the real yield has jumped made things worse.** The rule sells them
once the 10-year real yield (what Treasuries pay after inflation) has risen by more than a normal month's move, and buys
them back when the rise is over. From March 2012 to 2021, with the three stretches that gave the idea left out, that paid 4
times out of 26, and the average trip cost 0.41% of the book. Of 2,000 copies of the rule moved to random dates, 1,997 did
at least as well. How sure: the result is two standard errors on the wrong side of zero, enough to say that the rule does
not help this book, not enough to trade the opposite.

The same rule did pay on the 10-year Treasury from 1963 to 2002, and clearly: only 3 of 2,000 such copies did as well ($t$
3.78). But all of that gain came from alarms before 1990, when a rise in yields often went on for months. It is also a
result about the ordinary yield, not the real one: since 2004 only 68% to 71% of the alarms on one yield have a match on
the other, and the plan asked for 70% both ways.

The plan had settled this case before any data was read: if the second look fails, the card closes. No trial is asked for.
The rebuilt base book also holds most of this idea already, through its one-month trend: on 87% of the days the rule is
out, IEF has already trailed cash over the past month.

### Why it failed, in three lines

The full review, with every trip, is in section 9.

- **Where.** At the link "the rise goes on". A month after an alarm the 10-year yield stood 0.43 of a normal month's move
  higher in 1963 to 1989, and the real yield 0.24 lower in 2012 to 2021.
- **Why.** Before 1990 the Fed followed every second alarm with higher short rates; since 2012 one in six, and nothing at the
  alarm told which. Meanwhile holding bonds began to pay: nothing over cash before 1990, about 4% a year since, so every
  day out costs.
- **What to add.** First, size the three bond groups as one bet at all times instead of timing them. Second, act on an alarm
  only when the curve is flat, checked on other countries' bonds before anything else. None of ten other versions saved the
  rule: selling only Treasuries, only TIPS, only credit, half of it or the whole book lost, and so did a hedge, another
  signal, two other windows and another way back in.

### When each number was made

| what | kind | made on | data to |
|---|---|---|---|
| First look, the 10-year Treasury: [p7_looks.json](p7_looks.json), signal ledger row 55 | new analysis, run once | 2026-12-13 | 2002-12-30, from 1963 |
| Second look, the plain book's bond funds: same file, ledger row 56 | new analysis, run once | 2026-12-13 | 2021-12-31, from March 2012 |
| Checks on yields, volatility, futures positions and weights: [eda_results.json](eda_results.json), [panels.json](data/panels.json) | new analysis | 2026-12-13 | 2025-09-30 |
| **plain book**: five risk-parity sleeves without a trend gate, the ungated arm of `cond_thresh_disp_gate_track_a_rp` | re-read of a recorded run's saved weights and prices, no new backtest | run 2026-11-05, re-read 2026-12-13 | 2025-03-25 |
| **recorded book**: the same sleeves with the trend gate, `rp_trend_book_v1`, run `d8cba4eb` | re-read of a recorded run's saved weights, no new backtest | run 2026-11-04, re-read 2026-12-13 | 2025-03-25 |
| Failure review, section 9: [failure_review.json](data/failure_review.json) | the two looks' returns cut again on the same alarms; no new look, no trial | 2026-12-13, evening | 2021-12-31 |
| Five sandbox runs, section 9: [sandbox_log.jsonl](sandbox_log.jsonl) | new runs on training data, allowed 2026-12-13 (DX136), each made once and logged; no look, no trial | 2026-12-13, 21:38 | 2021-12-31, from March 2012 |
| The idea's own return curve | not run: it comes only with a recorded test | not run | not run |

**Assumptions.** Payoffs are returns over cash (the 3-month Treasury bill). The rule reads the yield of the day before and
trades at the close, so the first return it earns starts a full session after the yield was observed. 1963 to 2002: a
10-year par bond rebuilt each day from the published 10-year yield, held at 10% volatility, before cost. 2012 to 2021: the
seven bond funds at the plain book's own weights, before cost unless it says otherwise; one way costs 2 bp (1x) or 6 bp
(3x). The baseline curves are net of IBKR commissions and 5 bp of slippage, traded monthly at the next open.

### What the rule is

With $y_t$ the 10-year real yield shown on day $t$ (the value of the evening before) and $\sigma_t$ the standard deviation
of its last 252 daily changes:

- **Alarm, out of bonds** at the close of the first day with $y_t - y_{t-21} > \sigma_t \sqrt{21}$.
- **Back in** at the close of the first day with $y_t - y_{t-21} \leq 0$.
- While out, the base book's Treasuries (SHY, IEF, TLT), inflation-linked bonds (TIP) and credit (LQD, HYG, EMB) are in
  cash. Stocks and commodities keep their weights.
- **Payoff of a round trip:** $1 - \prod_{s=t+1}^{u} (1 + r_s)$, with $r_s$ the return over cash on day $s$ of what was
  sold at the close of $t$ and bought back at the close of $u$.

*Intuition:* a yield that only wobbles covers about $\sigma \sqrt{21}$ in a month, 0.21 points at the median since 2004.
The alarm says that this month rose by more than that. The bet is on late sellers: bond funds sell after their investors
have seen the loss, mortgage investors after their loans have lengthened, funds with a volatility target after volatility
has risen. If they are still selling, bonds go on falling and cash is the better place. If they are not, the rule sells low
and buys back higher.

*It is a bet on length.* The rule goes back in once the yield is no higher than a month ago. If that happens within the
first month, the yield is below the level at which the rule sold, so a short trip nearly always loses. Only a rise that
goes on for more than a month can pay.

*In a crash:* it steps out when yields rise, not when stocks fall. In a slump in which yields fall it stays in bonds.

**What it was meant to protect.** The plain book gives five groups of ETFs (stocks, Treasuries, TIPS, credit,
commodities) the same share of its risk, calmer funds heavier inside a group: $w_i \propto 1/\sigma_i$ within a group, and
$w_s (\Sigma w)_s$ equal across groups, reset monthly. Three of the five groups are bonds, and they hold 76% of the money
on the median alarm day. When the real yield jumps, all three fall together: in the [review this idea comes
from](../2026-12-13_rate_shock_episodes/README.md) the book lost in 16 of 17 such jumps since 2012.

### Key evidence

- **In the book's own years the sign is the wrong way round.** Its bonds earned more on the days the rule was out than on
  the days it was in ($t$ −1.98). Held all the time they had a Sharpe of 0.80, with the rule 0.39. After three times the
  cost a trip lost 0.49%.
- **One date is not to blame.** March 2020 alone cost 5.6%. Without it the average is still −0.20% (25 trips). With the
  three stretches that gave the idea counted in, it is −0.28% (27 trips, 7 paid).
- **The gain of the old years was over by 1990.** At 10% volatility the 90 alarms before 1990 paid +1.71% each, the 39 from
  1990 to 2002 −0.26%. Holding one bond instead of a constant risk: +0.53% and −0.28%.
- **Rises once went on for longer than chance, and no longer do.** On a yield with no memory the rule stays out for more than
  two months after about one alarm in ten. Before 1990 it did after 18 of 90 ($p$ 0.01), from 2012 to 2021 after 2 of 27.
  Length is what pays: from 1963 to 2002 all 23 trips of more than two months did, and 3 of the 61 that ended within one.
- **The late sellers are not there.** Eight weeks after an alarm, asset managers and leveraged funds together held more
  Treasury futures, not fewer (+0.26 standard deviations, against −0.04 from any week; standard error about 0.17), and bond
  volatility was no higher than before the rise (1.01 times).

![What each round trip of the rule paid](report/trips.png)

*One bar per alarm: blue, stepping out was right; orange, bonds earned more than cash while the rule was out. The lower
panel leaves out the three stretches of 2013, 2018 and 2021 that gave the idea. The two panels have different units.*

**2022 is not in these numbers.** Returns after 2021 are kept for a recorded test, so what the rule earned that year is not
known. From the review: the plain book's bonds lost 10.5 points from January to October 2022. By the end of 2021 the rule
had given up 7.7 points, all 27 trips counted, so it would have had to dodge about three quarters of that loss just to break
even. A slow fall like 2022 is also the case a trend rule already covers: the recorded book's gate had it 95% in cash from
1 February, and it made 0.5% while the plain book lost 13.1%.

### What we learned

1. **A jump says what has happened, not what comes next.** The rule does see the jumps: 22 of 29 since 2005, with 42% of the
   rise gone at the median. But its out spells last 18 sessions, and a yield with no memory gives 20. Once the alarm has
   rung, the rise goes on for no longer than chance.
2. **An old sample can be right and useless.** Forty years and a $t$ of 3.78 describe a bond market that no longer behaves
   that way. Published work finds a similar turn around 2000: until then the 10-year yield moved 0.56 points with each point
   on the one-year yield, on the day and over a year alike; since then 0.86 on the day and only 0.20 over a year ([Hanson,
   Lucca and Wright, 2019](https://libertystreeteconomics.newyorkfed.org/2019/03/the-sensitivity-of-long-term-interest-rates-a-tale-of-two-frequencies/)).
   Most of the first move is given back, and the rule sells right after the first move. Section 9 finds the same turn in our
   own numbers, already in 1990: the Fed stopped following the jumps.
3. **The bonds have to be sized, not timed.** This is the third rule that sells bonds after bad news and the third with the
   wrong sign: the 12-month trend of IEF ([IDEA-086](../../reports/IDEAS.md#idea-086), $t$ −0.82), the VIX curve on credit and
   TIPS (IDEA-089, 0.32% lost per alarm over 33 alarms), now the real yield. What is left needs no forecast: how many bonds
   the book may hold as one group.
4. **What I would not try again.** Another window, signal or way back in for this rule: each lost when it was run (section
   9). Other thresholds were not run, but the reason for the loss, that rises end quickly, would be the same. Nor the
   opposite rule, for the reason below.

### Other patterns seen (observed, not tested)

- **After an alarm bonds earned twice their usual return.** From 2012 to 2021 the book's bonds made +0.34% of the book over
  cash in the month after an alarm, against +0.16% in any month, and +0.62% in two months against +0.29%. Buying after a
  jump looks good in this table and would have lost from 1963 to 2002 (−0.64% in a month, against −0.06%). The sign belongs
  to the era, so neither side is a rule.
- **Leveraged funds sell before the alarm and stop after it.** In the eight weeks before, they cut their Treasury futures
  about twice as fast as usual (−0.31 standard deviations against −0.17), in the eight weeks after hardly at all (−0.03).
  Asset managers bought on both sides. The differences are no larger than the standard error, about 0.17.
- **Old yield data are smooth.** In the 1960s the published 10-year yield did not move on 30% of days, and one day's change
  ran on into the next (correlation 0.22, in the 1970s 0.18, since 2000 none). A month then moved 1.3 to 1.4 times what its
  days imply. Our rule waits a full day, but any daily rule on those years looks a little better than it was. A separate study
  reads the same yields for 1970 to 1992; its design was frozen first and nothing here changes it.
- **Alarms inside a fall of yields paid worst.** With the 10-year yield still more than half a point below its level of three
  months before, nine trips of the old years lost 0.56% on average, against a gain of 1.24% on the other 120. In the new
  years there was one such alarm, March 2020.

### What happens next

1. **The card is closed.** Decided 2026-12-13 (section 8). The failure review came after and leaves the
   verdict as it is. Nothing on this rule waits for data, a trial slot or money.
2. **Two refined ideas wait for a decision** (section 9, ranked): one risk budget for all bonds, always; and the alarm
   only with a flat curve, checked abroad first. Each would be a new card, marked `confirmation: holdout_only`.
3. **The first is also a design question for the base book's next version:** cap its bond sleeves as one group, and hold short
   TIPS in place of TIP. Short TIPS funds are not in the lake. `base_book_v1` itself will not run as drafted: its chance to
   pass is under 0.1% (DX126).
4. The theme rate-shock is closed: [close memo](../../../alpha_research/research/themes/rate-shock/close_memo.md).

## 1. Economic logic

The chain of the card, and what became of each link:

- **Who:** holders who sell on a rule after the price has moved. *Not seen:* the two groups we can watch buy after the alarm.
- **Pressure:** their selling keeps bonds under pressure for one to three months. *Not seen:* volatility does not rise, and
  mortgage bonds become only a little more sensitive to yields.
- **Trace:** a rise larger than a normal month's move marks the start. *Half true:* it finds the jumps in time, but the rises
  it finds go on for no longer than those of a yield with no memory.
- **Returns:** bonds then earn less than cash. *True before 1990, false in the years the book has existed.*

What made the rule pay before 1990 is in section 9: in half of the cases the Fed raised rates after the alarm. A hiking cycle
already under way at the alarm, the proxy the card had named, said little (+1.42% against +0.99%). What counted was the rise
still to come, and nobody knew that on the day. The late sellers of the card cannot be checked for those years, because the
futures reports start in 2006.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** who_slow_holders_sell (who), pressure_volatility_rises (pressure), look_core_bonds (returns), nominal_matches_real (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_slow_holders_sell` | who | Asset managers and leveraged funds cut their net long Treasury futures after an alarm | 8-week median change at or above zero | **refuted** — median change in standard deviations of all such changes; a futures short of a leveraged fund may be the other side of a cash bond | both, 8 weeks 0.26, alarms 56, share of alarms with a cut 0.38, both, any 8 weeks -0.04, both, 4 weeks 0.37, both, 13 weeks 0.21, asset managers, 4 weeks 0.2, asset managers, 8 weeks 0.07, asset managers, 13 weeks 0.17 |
| `who_weight_at_stake` | who | The books still hold the three sleeves when the alarm comes | gated book: median weight under 10% of NAV | holds — the gated book from 2005-09, the plain core from 2012-03, both to 2025-03 | gated book, median weight 0.352, quartiles 0.215 to 0.534, gated book, all days 0.368, alarms with under 5% 0.09, alarms 58, plain core, median weight 0.76, plain core, alarms 40 |
| `pressure_mortgage_extension` | pressure | Mortgage bonds behave like longer bonds after the alarm | median ratio of the slopes at or below 1.0 | undecided — slope = % return of MBB for a rise of one percentage point in the 10-year yield on the same day | median ratio 1.05, quartiles 0.89 to 1.21, share of alarms above 1 0.6, median slope before -3.99, median slope after -4.02, alarms 52 |
| `pressure_volatility_rises` | pressure | Bond volatility is higher after the alarm, so volatility-targeted holders must cut | median ratio at or below 1.0 in either period | **refuted** — volatility of the 10-year yield over 21 sessions after the alarm against 63 sessions before the rise | 1963 to 2002, median ratio 0.9, alarms then 129, 2004 to 2025, median ratio 1.01, alarms since 63 |
| `trace_early_enough` | trace | The alarm comes while a good part of the jump is ahead | fewer than 15 of 29 jumps seen, or median share gone above 67% | holds — jumps of 0.40 points or more in the 10-year real yield since 2005, dated with hindsight | jumps 29, seen 22, already out at the low 1, median sessions from the low 19, median share of the rise gone 0.42, fixed 0.25-point sign of the review 25 seen, 0.49 gone |
| `trace_round_trips` | trace | The alarm marks shocks, not every wiggle | more than 6 alarms a year, or out on more than 45% of sessions | undecided — a yield with no memory gives 3.3 alarms a year, 20 sessions, 30% out, 9% (simulated, plan §6) | alarms, 2004 to 2025 63, a_year, 2004 to 2025 2.9, median_sessions_out, 2004 to 2025 18, share_of_sessions_out, 2004 to 2025 0.225, new_alarm_within_10, 2004 to 2025 0.145, alarms, 1963 to 2002 129, a_year, 1963 to 2002 3.23, median_sessions_out, 1963 to 2002 22, share_of_sessions_out, 1963 to 2002 0.343, new_alarm_within_10, 1963 to 2002 0.102 |
| `look_old_treasuries` (P7) | returns | The 10-year Treasury earns less than cash after the alarm, in years no episode came from | slope at or below zero | holds — 1963 to 2002, every position at 10% volatility | slope, bp a day 6.02, t 3.78, p 0, p against shifted states 0.002, round trips 129, mean payoff % 1.11, t of the payoffs 2.72, p of the payoffs 0.004, information ratio 0.63 |
| `look_core_bonds` (P7) | returns | The plain core's own bond sleeves do the same, with the real yield as the signal | slope at or below zero | **refuted** — March 2012 to 2021, without the review's three stretches, in % of the book | slope, bp a day -2.14, t -1.98, p 0.976, p against shifted states 0.999, round trips 26, mean payoff % -0.41, t of the payoffs -1.87, p of the payoffs 0.963, information ratio -0.8, mean payoff % after 3x cost -0.494, slope with the three stretches, bp a day -1.17 |
| `fail_reversal` | failure:rates_falling | An alarm inside a falling trend of yields is the false one | — (reported) | undecided — reported: share of alarms within 63 sessions after a falling-rates day | all alarms 0.4, alarms 192, 1960s 0.10 of 30, 1970s 0.44 of 34, 1980s 0.50 of 26, 1990s 0.55 of 33, 2000s 0.62 of 24, 2010s 0.20 of 25, 2020s 0.40 of 20 |
| `fail_dash_for_cash` | failure:vol_spike | In a dash for cash more of the jump is over when the alarm comes | — (reported) | undecided — reported: the split by the VIX was already known from the review | alarms during a volatility spike 0.1, alarms 63, jumps that began with the VIX above its three-month value 8, never seen of those 4, other jumps 18, share gone in the others 0.47, never seen of the others 3 |
| `fail_fed_buying` | failure:qe_expanding | While the Fed buys, jumps are rarer | — (reported) | undecided — reported: alarms on the real yield, 2004 to 2025-09 | years, buying on 7.5, alarms, buying on 18, a_year, buying on 2.39, share_out, buying on 0.192, years, buying off 14.2, alarms, buying off 45, a_year, buying off 3.17, share_out, buying off 0.243 |
| `fail_slow_rise` | failure:hiking_cycle | In an announced hiking cycle the rule trades back and forth | — (reported) | undecided — reported: a quick new alarm comes within 10 sessions of a return | 1963 to 2002, hiking: alarms a year 3.45, 1963 to 2002, hiking: quick new alarms 3 of 37, 1963 to 2002, not hiking: alarms a year 3.19, 1963 to 2002, not hiking: quick new alarms 10 of 92, 2004 to 2025, hiking: alarms a year 3.5, 2004 to 2025, hiking: quick new alarms 2 of 10, 2004 to 2025, not hiking: alarms a year 2.81, 2004 to 2025, not hiking: quick new alarms 7 of 53 |
| `coverage` | trace | The inputs cover the window, and a row shows the yield of the day before | a row shows a yield of its own day or later | holds — dates only; the other rows follow a day on which one of the two markets was closed | DFII10 2003-01-02 to 2025-09-29, 5690 days, longest gap 4, DGS10 1962-01-02 to 2025-09-29, 15921 days, longest gap 5, DGS2 1976-06-01 to 2025-09-29, 12329 days, longest gap 5, DTB3 1954-01-04 to 2025-09-29, 17927 days, longest gap 5, ETFs, loaded from 2003 SHY 2003-01-02, IEF 2003-01-02, TLT 2003-01-02, TIP 2003-12-08, LQD 2003-01-02, HYG 2007-04-12, EMB 2007-12-20, MBB 2007-03-19, ETF sessions without a return 0, futures positions bond from 2006-06-13 (1008 weeks), ultra bond from 2010-03-02 (814 weeks), 10-year from 2006-06-13 (1008 weeks), ultra 10-year from 2016-03-08 (498 weeks), 5-year from 2006-06-13 (1008 weeks), rows that show the session before 0.991, rows that show their own day or later 0, first row of the gate 2004-01-05, sessions checked 5722 |
| `nominal_matches_real` | trace | The nominal yield may stand in for the real yield before 2003 | under 70% of alarms matched within 10 sessions, either way | **refuted** — the first look speaks about nominal yields only | real alarms with a nominal one near 0.71, real alarms 63, nominal alarms with a real one near 0.68, nominal alarms 66, sessions with the same state 0.87, both out 0.81 |
| `filter_counts` | trace | The counts do not hang on the exact window and threshold | — (reported; the rule does not change) | undecided — reported: alarms a year and share out at 0.75, 1, 1.25 and 1.5 normal moves | 1963 to 2002, 10 sessions 6.8 a year, 36%; 5.7 a year, 31%; 4.7 a year, 26%; 3.9 a year, 21%, 1963 to 2002, 21 sessions 3.9 a year, 39%; 3.2 a year, 34%; 2.6 a year, 29%; 2.2 a year, 25%, 1963 to 2002, 42 sessions 2.3 a year, 39%; 2.0 a year, 35%; 1.7 a year, 30%; 1.3 a year, 26%, 2004 to 2025, 10 sessions 7.9 a year, 29%; 5.6 a year, 23%; 4.0 a year, 18%; 2.9 a year, 14%, 2004 to 2025, 21 sessions 4.4 a year, 28%; 2.9 a year, 22%; 2.1 a year, 18%; 1.7 a year, 15%, 2004 to 2025, 42 sessions 1.9 a year, 29%; 1.5 a year, 23%; 1.2 a year, 19%; 0.9 a year, 15% |
| `cost_per_round_trip` | returns | A round trip costs little beside the moves it tries to miss | — (reported) | undecided — reported: the seven ETFs at the plain core's weights on each alarm, sold and bought back | measured, bp one way SHY 1.4, IEF 1.2, TLT 1.3, TIP 1.1, LQD 1.1, HYG 1.4, EMB 1.3, ETFs on the 2 bp floor 7, median round trip at 1x, bp of the book 3, at 3x 9.1, alarms 40, cost table 2026-12-07 |
| `power_measured` | returns | After the looks, a recorded test would pass with a probability of at least 10% | updated pass probability under 10% | holds — the line for a new idea is 10% (DX130); 13.6 years, BH p at most 0.067 over three tests | information ratio, 1963 to 2002 0.63, prior 0.15, updated 0.325, pass probability before 0.073, pass probability after 0.209, with a start in 2004 0.305 |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_sold_before` | who | The same holders had already sold when the alarm came, and the answer above is not an effect of open interest | — (reported) | undecided — reported: open interest held at its value before the alarm | both, 8 weeks up to the alarm 0.03, both, 8 weeks up to the alarm: share of alarms with a cut 0.49, both, 8 weeks after 0.2, both, 8 weeks after: share of alarms with a cut 0.39, both, any 8 weeks 0.02, asset managers, 8 weeks up to the alarm 0.32, asset managers, 8 weeks up to the alarm: share of alarms with a cut 0.4, asset managers, 8 weeks after 0.25, asset managers, 8 weeks after: share of alarms with a cut 0.36, asset managers, any 8 weeks 0.17, leveraged funds, 8 weeks up to the alarm -0.31, leveraged funds, 8 weeks up to the alarm: share of alarms with a cut 0.62, leveraged funds, 8 weeks after -0.03, leveraged funds, 8 weeks after: share of alarms with a cut 0.52, leveraged funds, any 8 weeks -0.17 |
| `old_quotes_are_smooth` | trace | The daily yields of the 1960s and 1970s are prices one could have traded at | — (reported) | undecided — reported: correlation of one day's change of the 10-year yield with the next; a traded price has about none, and its month moves about as much as its days imply | 1960s 0.22, 30% of days unchanged, a month moves 1.32 times what its days imply, 1970s 0.18, 16% of days unchanged, a month moves 1.40 times what its days imply, 1980s 0.08, 6% of days unchanged, a month moves 1.16 times what its days imply, 1990s 0.08, 9% of days unchanged, a month moves 1.02 times what its days imply, 2000s 0.00, 8% of days unchanged, a month moves 0.99 times what its days imply, 2010s -0.03, 8% of days unchanged, a month moves 0.95 times what its days imply, 2020s 0.02, 7% of days unchanged, a month moves 0.98 times what its days imply, bond held for 10% volatility, 1963 to 1965 9.1 times, bond held for 10% volatility, 1966 to 1989 1.8 times, bond held for 10% volatility, 1990 to 2002 1.5 times |
| `long_rises_are_rarer` | trace | Rises that go on for two months were more common when the rule paid | — (reported) | undecided — reported: length of the out spells; no return is read | 1963 to 1989 51 of 90 over 21 sessions, 18 over 42, 1990 to 2002 17 of 39 over 21 sessions, 5 over 42, 2012 to 2021, real yield 7 of 27 over 21 sessions, 2 over 42, 2022 to 2025, real yield 6 of 15 over 21 sessions, 1 over 42, a yield with no memory, simulated 9% to 11% over 42 sessions, p of so many in 1963 to 1989 by chance 0.01, alarms inside a dated jump, 2004 to 2025 47 of 63 |
| `round_trips_read_again` (P7) | returns | What the saved round trips of the two looks say beyond their average (no new look) | — (reported) | undecided — reported: read off data/round_trips_p7_1.csv and data/round_trips_p7_2.csv | alarms of 1963 to 1989, 10% volatility +1.71%, t 3.16, 90 trips, alarms of 1990 to 2002, 10% volatility -0.26%, t -0.55, 39 trips, alarms of 1963 to 1989, one bond +0.53%, t 2.01, 90 trips, alarms of 1990 to 2002, one bond -0.28%, t -0.81, 39 trips, ten best trips' share of the total, 1963 to 2002 0.86, 2012 to 2021 without March 2020 -0.20%, t -2.84, 25 trips, 2012 to 2021, sum of all trips, % of the book -10.6, with the three stretches counted in -7.7, trips of up to 21 sessions that paid, 1963 to 2002 3 of 61, trips of 22 to 42 that paid, 1963 to 2002 27 of 45, trips of more than 42 that paid, 1963 to 2002 23 of 23, trips of up to 21 sessions that paid, 2012 to 2021 1 of 19, trips of 22 to 42 that paid, 2012 to 2021 2 of 5, trips of more than 42 that paid, 2012 to 2021 1 of 2 |
| `what_a_test_would_need` (P7) | returns | After the second look a recorded test, which would read March 2012 to September 2025, could still pass | — (reported) | undecided — reported: the bond sleeves stand in for the whole book, as in plan §6; arithmetic on the saved looks | years of the test already read 9.8, years left 3.8, information ratio in the years read, three stretches counted in -0.49, t the test asks for 2.01, information ratio needed after 2021 3.2, needed if those years were 1.5 times as volatile 2.4, for comparison, the first look 0.63 |
<!-- eda-checks:end -->

Rows marked post hoc were added after the two looks. They carry no claim and did not change the verdict.

- **Who sells late: refuted.** Over eight weeks the two groups together added 0.26 standard deviations at the median of 56
  alarms; they cut after 38% of them. Futures are not the whole market: a bond fund can sell bonds outright, and a
  leveraged fund's short futures are often the other side of bonds it owns. What is ruled out is visible selling by these
  two groups.
- **The books still hold the bonds when the alarm comes: holds.** 76% of the plain book, 35% of the recorded book.
- **Pressure: refuted, one part open.** Mortgage bonds fell 1.05 times as much per point as before (the plan asked for 1.10).
  The yield's volatility in the month after was 0.90 times that before the rise in the old years and 1.01 since 2004.
- **Trace: early enough, but not a mark of something lasting.** The review's fixed sign of 0.25 points saw 25 of the 29 jumps
  with 49% gone; this rule 22 with 42%. An alarm follows a return within ten sessions in 15% of cases, against 9% for a yield
  with no memory.

### The two looks, three readings each

<!-- table:looks -->

|  | 10-year Treasury, 1963 to 2002 | plain book's bond funds, 2012 to 2021 |
|---|---|---|
| return a day while held, minus return a day while out | +6.0 bp of the position | −2.1 bp of the book |
| **1.** recorded test: t, one-sided p | 3.78, under 0.001 | −1.98, 0.976 |
| **2.** of 2,000 copies of the rule moved to random dates, how many did as well | 3 | 1,997 |
| **3.** round trips: t, one-sided p of their payoffs | 2.72, 0.004 | −1.87, 0.963 |
| mean payoff of a round trip | +1.11% of the position | −0.41% of the book |
| round trips that paid | 53 of 129 | 4 of 26 |
| Sharpe of these bonds held all the time / with the rule | −0.10 / 0.33 | 0.80 / 0.39 |
| information ratio of the rule over holding | 0.63 | −0.80 |
| verdict in the plan's words | **holds** | **refuted** |

<!-- /table -->

The two columns are two tests of one rule on different holdings, not two books competing.
They are not scaled to the same volatility, so read the signs and the $t$ values, not the sizes.

*How to read it:* the first line asks whether bonds earned less per day while the rule was out; above zero is what the card
expects. The moved copies keep the rule's own rhythm, the same number and length of out spells, and put them on other dates:
if many of them do as well, the dates carried no information. The round trips count each alarm once, however long it lasted.
A look holds only if all three readings have a p of 0.10 or less, and is refuted if the first line is zero or below.

Both looks were rebuilt once more with separate code from the lake's files: the same 129 and 27 alarms, +6.03 and −2.28 bp
instead of +6.02 and −2.14. The small gap in the second comes from days on which only one of the two markets was open.

**Where the payoff came from.** Mean payoff of a round trip, number of trips in brackets; no claim attached:

<!-- table:split -->

|  | 10-year Treasury, 1963 to 2002 | plain book's bond funds, 2012 to 2021 |
|---|---|---|
| alarm in the 1960s | +2.05% (30) |  |
| alarm in the 1970s | +1.74% (34) |  |
| alarm in the 1980s | +1.27% (26) |  |
| alarm in the 1990s | −0.10% (33) |  |
| alarm in the 2000s | −1.12% (6) |  |
| alarm in the 2010s |  | −0.22% (22) |
| alarm in the 2020s |  | −1.45% (4) |
| rise led by the 2-year yield | +0.82% (35) | −0.24% (8) |
| rise led by the 10-year yield | +0.34% (43) | −0.48% (18) |
| yields falling (10-year down more than 0.50 in 63 sessions) | −0.56% (9) | −5.60% (1) |
| not: yields falling (10-year down more than 0.50 in 63 sessions) | +1.24% (120) | −0.20% (25) |
| Fed buying (balance sheet up more than 2% in 13 weeks) |  | −0.75% (9) |
| not: Fed buying (balance sheet up more than 2% in 13 weeks) |  | −0.23% (17) |
| Fed hiking (funds rate up more than 0.75 in 126 sessions) | +1.42% (37) |  |
| not: Fed hiking (funds rate up more than 0.75 in 126 sessions) | +0.99% (92) | −0.41% (26) |

<!-- /table -->

**The path after an alarm**, beside the path after any day of the same years. Mean return over cash, in brackets the share
that lost:

<!-- table:path -->

| sessions later | 10-year Treasury, 1963 to 2002: after an alarm | after any day | plain book's bond funds, 2012 to 2021: after an alarm | after any day |
|---|---|---|---|---|
| 5 sessions | −0.19% (51%) | −0.02% (50%) | +0.33% (25%) | +0.04% (41%) |
| 10 sessions | −0.55% (56%) | −0.03% (50%) | +0.35% (29%) | +0.08% (39%) |
| 21 sessions | −0.64% (56%) | −0.06% (50%) | +0.34% (35%) | +0.16% (36%) |
| 42 sessions | −1.14% (52%) | −0.09% (51%) | +0.62% (26%) | +0.29% (33%) |
| 63 sessions | −1.10% (53%) | −0.12% (52%) | +0.66% (22%) | +0.41% (35%) |

<!-- /table -->

### Three round trips day by day: the two worst and the best

**March 2020, the worst.** The rule sold at the close of 18 March, one day before the real yield's top, at the end of a rush
for cash in which holders sold whatever they could. The Fed had cut to zero on 15 March and promised unlimited buying on
23 March. By the 27th the yield had fallen from 0.55% to −0.22%, and the rule bought every fund back at a higher price, TIP
10.5% and TLT 16.2% above its sale. TIP alone was nearly half of the cost, because the book holds a quarter of its money
there.

![March 2020: out on 18 March, one day before the top of the real yield](report/trip_2020.png)

**March 2017, the second worst.** The alarm came three sessions before a widely expected rate rise. The real yield fell 0.11
points on the day of the rise and went on falling: the news was in the price, and the rule sold it.

![March 2017: out three sessions before an expected rate rise](report/trip_2017.png)

**September to November 2018, the best.** The alarm came a week before another rate rise, but this time the yield went on
rising for seven weeks, and credit fell with stocks from October. Stepping out gained 0.75 points in 43 sessions.

![September to November 2018: the yield went on rising for seven weeks](report/trip_2018.png)

*The yield is in % and the funds are levels with 100 at the close of the alarm day. Sources: FRED (DFII10) and the fund
prices saved with the recorded run of 2026-11-05; Fed dates from the official calendar in the lake; drawn 2026-12-13.*

<!-- table:trips -->

| fund | 18 Mar 2020 to 27 Mar 2020: weight sold | price while out | stepping out, points | 10 Mar 2017 to 3 Apr 2017: weight sold | price while out | stepping out, points | 19 Sep 2018 to 19 Nov 2018: weight sold | price while out | stepping out, points |
|---|---|---|---|---|---|---|---|---|---|
| TIP | 25% | +10.5% | −2.53 | 23% | +1.7% | −0.39 | 24% | −0.9% | +0.31 |
| EMB | 8% | +13.7% | −0.99 | 6% | +1.9% | −0.11 | 4% | −1.7% | +0.07 |
| LQD | 7% | +10.8% | −0.79 | 6% | +2.1% | −0.13 | 6% | −1.8% | +0.13 |
| TLT | 3% | +16.2% | −0.40 | 3% | +4.0% | −0.10 | 3% | −0.9% | +0.03 |
| HYG | 6% | +5.5% | −0.36 | 9% | +1.7% | −0.14 | 10% | −2.7% | +0.28 |
| IEF | 6% | +4.5% | −0.26 | 6% | +2.0% | −0.11 | 7% | +0.8% | −0.03 |
| SHY | 25% | +0.6% | −0.16 | 25% | +0.4% | −0.08 | 25% | +0.5% | −0.04 |
| all seven | 80% |  | **−5.48** | 77% |  | **−1.06** | 78% |  | **+0.75** |

<!-- /table -->

*Points are percent of the book, added up day by day; the look compounds them, so its three totals are −5.60, −1.06 and
+0.76.* A rate rise within a week of the alarm went with a loss in 2017 and a gain in 2018. The signal did not tell the two
apart: the yield had risen 0.20 points in a month, against a normal 0.17, in 2017, and 0.13 against 0.12 in 2018.

## 3. Standard panels

### P1 signal and input audit

- **Coverage.** The real yield has 5,690 values from January 2003 to 29 September 2025, the 10-year yield 15,921 from January
  1962, the 2-year from June 1976, the bill from 1954; no gap is longer than five days. No bond fund lacks a return on a
  session since it began.
- **Timing.** On 99.1% of rows the yield shown is that of the session before. On the rest it is older, after a day on which
  one market was closed. It is never the day's own.
- **The bond built from yields** tracks the real thing: since 2003 its daily return has a correlation of 0.96 with IEF's. It
  is a little more volatile (7.8% against 6.8%), because IEF holds bonds of seven to ten years.
- **Constant risk means a large bond position in the quiet years:** 9.1 bonds at the median from 1963 to 1965, 1.8 from 1966
  to 1989. That is why the first look is stated both ways above.
- **Days out.** 22% of sessions since 2004: none in 2009, 47% in 2013, 41% in 2018, 58% in 2022.

![The real yield, the rule's alarms and the rise that sets them off, 2004 to 2025](report/alarms_real.png)

*Shaded: the rule is out of bonds. Below: an alarm comes when the blue line crosses the dotted one; the rule goes back in
when the blue line is at zero. On the page, the year buttons show single stretches with one dot per trading day and closed
days blank.*

![The 10-year yield and the rule's alarms, 1963 to 2002](report/alarms_old.png)

### P4 events, regimes and change over time

Ten of the 63 out spells since 2004 contain a named event (among them Lehman, the taper scare of 2013, February 2018, March
2020 and the failure of SVB); most alarms are ordinary rises. The monthly share of sessions out shows no break since 2004.
All alarms and the 29 dated jumps are listed in [panels.json](data/panels.json).

<!-- table:decades -->

| rule on | decade | years | alarms | alarms a year | share of sessions out |
|---|---|---|---|---|---|
| 10-year yield, 1963 to 2002 | 1960s | 6.9 | 30 | 4.3 | 48% |
|  | 1970s | 9.9 | 34 | 3.4 | 37% |
|  | 1980s | 9.9 | 26 | 2.6 | 32% |
|  | 1990s | 9.9 | 33 | 3.3 | 28% |
|  | 2000s | 3.0 | 6 | 2.0 | 23% |
| 10-year yield, 2004 to 2025 | 2000s | 6.0 | 21 | 3.5 | 29% |
|  | 2010s | 10.0 | 29 | 2.9 | 26% |
|  | 2020s | 5.7 | 16 | 2.8 | 28% |
| real yield, 2004 to 2025 | 2000s | 6.0 | 18 | 3.0 | 22% |
|  | 2010s | 10.0 | 25 | 2.5 | 20% |
|  | 2020s | 5.7 | 20 | 3.5 | 27% |

<!-- /table -->

<!-- table:proxies -->

| state | years in it | alarms a year, in / outside | sessions out, in / outside | quick new alarms, in / outside |
|---|---|---|---|---|
| yields falling (10-year down more than 0.50 in 63 sessions) | 2.4 | 0.8 / 3.2 | 2% / 25% | 1 of 2 / 8 of 61 |
| volatility spike (VIX above 1.5 times its 21-session low) | 1.5 | 3.9 / 2.8 | 27% / 22% | 1 of 6 / 8 of 57 |
| Fed buying (balance sheet up more than 2% in 13 weeks) | 7.5 | 2.4 / 3.2 | 19% / 24% | 3 of 18 / 6 of 45 |
| Fed hiking (funds rate up more than 0.75 in 126 sessions) | 2.9 | 3.5 / 2.8 | 34% / 21% | 2 of 10 / 7 of 53 |
| yields rising (10-year up more than 0.50 in 63 sessions) | 2.6 | 4.2 / 2.7 | 55% / 18% | 2 of 11 / 7 of 52 |

<!-- /table -->

![Net Treasury futures positions around an alarm (post hoc)](report/positions.png)

*Net long position of each group in five Treasury futures, weighted by duration, as a change from the last report before
the alarm, with open interest held fixed; one unit is the standard deviation of an 8-week change. Dotted: the same change
from any week.*

### P8 redundancy

The plan's line was 80%: above it, the rule is mostly the one-month trend of bonds. It is 87%. The rebuilt base book trades
that trend in every ETF, as one of the three legs of its trend sleeve, and it can go short. The reverse does not hold: the
rule is out on 45% of the days with such a trend, those after a large move. The recorded book's trend gate had also cut
these funds already, to 0.17 of full weight on the days the rule is out, against 0.47 on the others.

<!-- table:overlap -->

| other sign | on while the gate is out | on while it is in | gate out while the sign is on | correlation |
|---|---|---|---|---|
| IEF behind cash over 21 sessions | 87% | 31% | 45% | 0.47 |
| over 63 sessions | 71% | 34% | 38% | 0.32 |
| over 252 sessions | 61% | 32% | 36% | 0.25 |
| 10-year yield up more than 0.50 in 63 sessions | 29% | 7% | 55% | 0.29 |
| SPY and IEF move together | 34% | 20% | 33% | 0.14 |
| VIX above its three-month value | 10% | 10% | 21% | −0.01 |

<!-- /table -->

### Baseline books: what a test would have judged the idea against

The idea's own curve is not drawn, because no recorded test ran. These are the review's saved curves: the plain book (what
the rule would gate), the recorded book with its trend gate, the 60/40 (SPY 60, IEF 40) and SPY, all net of the same costs,
March 2012 to March 2025. The dotted line marks the end of the second look.

**Same volatility, 10% a year.** Each return over cash is multiplied by one number for the whole history. The plain book
would need 2.2 times its capital on average, the recorded book 4.5 times at the peak: a comparison after the fact, not a
sizing.

![Growth of 1 and fall from the last high, every book at 10% volatility](report/growth_vol10.png)

<!-- table:vol_10 -->

|  | plain book | recorded book | 60/40 | SPY |
|---|---|---|---|---|
| return over cash times | 2.53 | 4.23 | 1.04 | 0.61 |
| volatility | 10.0% | 10.0% | 10.0% | 10.0% |
| Sharpe | 0.14 | 0.26 | 0.78 | 0.77 |
| return over cash, a year | 1.35% | 2.60% | 7.76% | 7.73% |
| deepest fall | −33.9% | −28.0% | −22.1% | −21.5% |
| return over cash / deepest fall | 0.04 | 0.09 | 0.35 | 0.36 |

<!-- /table -->

**Same deepest fall, 10%.**

![Growth of 1 and fall from the last high, every book at a 10% deepest fall](report/growth_maxdd10.png)

<!-- table:maxdd_10 -->

|  | plain book | recorded book | 60/40 | SPY |
|---|---|---|---|---|
| return over cash times | 0.71 | 1.39 | 0.48 | 0.27 |
| volatility | 2.8% | 3.3% | 4.6% | 4.5% |
| return over cash, a year | 0.38% | 0.85% | 3.55% | 3.47% |
| deepest fall | −10.0% | −10.0% | −10.0% | −10.0% |
| return over cash / deepest fall | 0.04 | 0.08 | 0.35 | 0.35 |

<!-- /table -->

## 4. Failure conditions

| the card's condition | what the plan expected | what the signal shows | payoff at such alarms, against the others (no claim) |
|---|---|---|---|
| the rise reverses within weeks · `rates_falling` | a quarter of alarms come within three months of falling yields | 40% of 192: 10% in the 1960s, 62% in the 2000s, 20% in the 2010s | old years −0.56% (9) against +1.24% (120); new years −5.60% (1) against −0.20% (25) |
| a dash for cash that the Fed ends · `vol_spike` | more of the jump is gone when the alarm comes | mixed: of 8 jumps that began with the VIX above its three-month value, 4 raised no alarm and one began with the rule already out; in the few left, less was gone than in the other 18 jumps (47%) | not shown: two trips only |
| the Fed buys bonds · `qe_expanding` | fewer alarms | yes: 2.4 a year against 3.2, out on 19% of sessions against 24% | new years −0.75% (9) against −0.23% (17) |
| a slow, announced rise · `hiking_cycle` | at least 1.5 times as many alarms and quick returns | no: since 2004, 3.5 alarms a year against 2.8, quick new alarms after 2 of 10 against 7 of 53 | old years +1.42% (37) against +0.99% (92) |

Which day: vol_spike by the known day (the state on a row uses the VIX close of the session before).

In the first row the share counts alarms within three months after such a state, the payoff only alarms on a day in it. The
plan counted 19 other jumps in the second row. One of them began before the three-month VIX
starts in our data, so 18 are left. No trip of 2012 to 2021 counts as a hiking cycle: the rate rises of 2015 to 2018 were
slower than the proxy's 0.75 points in six months.

## 5. Spec choices

None proposed. For the record: the condition harness would also have needed a daily gate on a monthly book. How the counts
move with the window and the threshold is in the row `filter_counts`. The returns of four other settings were read later, in
the sandbox runs of section 9; all lost.

## 6. Prior and power

- **Before the looks:** information ratio 0.15, pass probability 0.073, under the 0.10 line for new ideas (DX130).
- **After them, by the plan's formula:** 0.209. That formula takes in the first look only, and the plan closes the card on
  the second look whatever it gives.
- **Why 0.209 is not a reason to test** (post hoc, arithmetic on the saved looks). A recorded test would read March 2012 to
  September 2025, 13.6 years, and 9.8 of them are the ones just read, with an information ratio of −0.49 when the three
  stretches are counted in. To reach its line the rule would need an information ratio of 3.2 in the years after 2021, or
  2.4 if those years were one and a half times as volatile. Its best showing, the first look, was 0.63.

## 7. Predictive looks

Predictive looks: 2

- **P7-1** (ledger row 55): the 10-year Treasury, 1963 to 2002, 9,976 sessions. *Holds.*
- **P7-2** (ledger row 56): the plain book's seven bond funds, March 2012 to 2021, 2,317 sessions without the three
  stretches. *Refuted.* With them the slope is −1.2 bp a day and the verdict the same.

Both stop before the holdout, ran once, in this order, after the design of the 1970 to 1992 study was committed (86e0398e). The third look the
rules allow stays unspent. The rows `round_trips_read_again` and `what_a_test_would_need` read these two looks' saved files
and are not new looks.

## 8. Conclusion

Recommendation: close
Reason: in the book's own years the rule paid on 4 of 26 alarms and cost 0.41% of the book on average (P7-2 refuted, $t$ −1.98), which closes the card by the rule the plan fixed before any data; the first look held ($t$ 3.78), but on nominal yields and only through alarms before 1990; the late sellers the card relies on are not seen; and the rebuilt base book already holds the idea through its one-month trend (87% overlap).
Concluded: 2026-12-13
Lead decision: close (decided 2026-12-13). The second look fails in the book's own years ($t$ −1.98, 4 of 26 trips paid); the first look's gain comes only from alarms before 1990 and rests on nominal yields; and the rule cost 0.41% of the book on average.

## 9. Failure review

*Added on 2026-12-13 after the card was closed, under the rule decided that evening: a failed check is taken apart in the
data before the work on an idea stops. It cuts the returns of the two looks again, on the same alarms. No new look, no trial,
no number of either look changes, and nothing after 2021 is opened. Code: [failure_review.py](failure_review.py); numbers:
[failure_review.json](data/failure_review.json); every trip: [1963 to 2002](data/failure_trips_old.csv), [2012 to
2021](data/failure_trips_new.csv). Five sandbox runs came after it, under "Scope comparison".*

*Fixed before reading:* five states at the alarm for both samples, three more for the new one, two that were to be read by rank
only (the 2-year yield, the Fed's buying), and the four scopes were committed (741d18b4) before any of their splits was read.
The two states marked "added", and the question whether the Fed followed, came after that first read.

### Where it failed

**At the link "the rise then goes on".** The card needs holders who sell late, pressure that lasts, a rise that goes on after
the alarm, and bonds that earn less than cash meanwhile. What closed the card is the last number, 4 trips of 26. It was lost
one link earlier: after the alarm the yield stopped rising.

<!-- table:failed -->

| link | what it says | measured as | needed | found |  |
|---|---|---|---|---|---|
| who | holders who follow rules sell late | Treasury futures of two groups, 8 weeks after an alarm, standard deviations | −0.25 or lower | +0.26 | failed |
| pressure | volatility rises and forces more selling | yield volatility after the alarm against before the rise | 1.15 or higher in both | 1963 to 2002: 0.90<br>2004 to 2025: 1.01 | failed |
| trace | the alarm comes in time | jumps seen; share of the jump already gone | at least 22 of 29; at most 50% | 22 of 29; 42% | held |
| **trace** | **the rise then goes on** | change of the yield over the next 21 sessions, in normal months' moves, against any day | above any day | 1963 to 1989: +0.43 against +0.19<br>**2012 to 2021: −0.24 against −0.10** | held, then **failed** |
| returns | bonds earn less than cash while the rule is out | round trips that paid, average payoff, 2012 to 2021 | average above 0 | 4 of 26, −0.41% | failed |

<!-- /table -->

*Needed: the pass marks of the plan, written before any data were read. The fourth line is the comparison this review added.*

The first two links failed as well. They say who sells and why; whether the rule pays hangs directly on the fourth.

The rest of the rule did its part. The alarm saw 22 of 29 jumps, three quarters of the book was in bonds when it rang, and a
round trip cost 3 bp of the book (9 bp at three times the cost) against the 41 bp it lost.

![How far the yield went after an alarm, in three stretches of years](report/path.png)

*Solid: the average path after an alarm, the 10-year yield to 2002 and the 10-year real yield after that. Dotted: after any
day of the same years. One unit is a normal month's move, the alarm's own yardstick. Linear scale. These are yields, so
there is no cost in them.*

<!-- table:after -->

| after the alarm | 1963 to 1989 | 1990 to 2002 | 2012 to 2021 |
|---|---|---|---|
| 5 sessions | +0.10 ± 0.05 (+0.05) | −0.05 ± 0.07 (−0.03) | −0.33 ± 0.17 (−0.03) |
| 10 sessions | +0.30 ± 0.10 (+0.09) | −0.05 ± 0.10 (−0.05) | −0.31 ± 0.20 (−0.05) |
| 21 sessions | +0.43 ± 0.17 (+0.19) | −0.06 ± 0.14 (−0.11) | −0.24 ± 0.25 (−0.10) |
| 42 sessions | +0.69 ± 0.22 (+0.39) | +0.01 ± 0.19 (−0.22) | −0.63 ± 0.26 (−0.17) |
| 63 sessions | +0.79 ± 0.29 (+0.58) | +0.01 ± 0.28 (−0.33) | −0.49 ± 0.28 (−0.20) |

<!-- /table -->

*Mean, plus or minus one standard error; after any day in brackets.* Before 1990 the yield stood higher still one, two and
three months after the alarm. From 1990 to 2002 it went nowhere. Since 2012 it has come back down. The errors are wide, so
the path shows the mechanism and the payoffs carry the proof: +1.71% a trip before 1990 ($t$ 3.2) and −1.19% since 2012 at the
same risk ($t$ −2.8).

### Why, in the data

**1. The Fed stopped following.** Split the alarms by what the 3-month bill did in the next 63 sessions. Before 1990 it rose by
at least 0.25 points, one step of the Fed, after 44 of 90 alarms. There the 10-year yield went on rising, by 0.36 points, and
stepping out paid +3.15%. After the other 46 it fell back by 0.18, and stepping out made +0.33%, which is nothing ($t$ 0.6).
From 1990 the Fed followed 7 alarms of 38, since 2012 4 of 25. Those four did not pay either, because the 10-year yield hardly
moved after them (+0.02 points): the next step was in the price. Without any line at 0.25, the two go together before 1990
(rank correlation of the bill's move and the payoff 0.33, $p$ 0.001) and no longer after (0.11, then 0.05). Nobody has this
number on the day of the alarm. It explains the result and is not a signal.

The alarm itself never foresaw the Fed. After any day of the same years the bill rose that much in 43%, 17% and 11% of the
cases, after an alarm in 49%, 18% and 16%. What changed is how often the Fed raised rates at all.

![What the 3-month bill did after each alarm, and what stepping out paid](report/fed.png)

*One dot per alarm, the same axes in all three panels, both linear; above each panel, how many of the alarms the Fed followed.
Across: the change of the 3-month bill in the 63 sessions after the alarm. Payoffs at 10% volatility, over cash, before cost. The
dotted line marks +0.25 points, the line drawn for "the Fed followed"; no other line was tried. The short lines are the means
on either side of it. The last panel leaves out the days in the three stretches that gave the idea; with them counted, one of
the four followed alarms paid, January 2018.*

<!-- table:eras -->

|  | 1963 to 1989 | 1990 to 2002 | 2012 to 2021 |
|---|---|---|---|
| alarms | 90 | 39 | 26 |
| 10-year yield over the next 21 sessions, normal months' moves (after any day) | +0.43 (+0.19) | −0.06 (−0.11) | −0.24 (−0.10) |
| the Fed followed: 3-month bill at least 0.25 points higher 63 sessions later (after any day) | 44 of 90, 49% (43%) | 7 of 38, 18% (17%) | 4 of 25, 16% (11%) |
| 10-year yield over those 63 sessions: the Fed followed / it did not, points | +0.36 / −0.18 | +0.33 / −0.08 | +0.02 / −0.06 |
| payoff of a trip when the Fed followed | +3.15% (24 of 44) | +0.83% (3 of 7) | −1.82% (0 of 4) |
| payoff when it did not | +0.33% (18 of 46) | −0.46% (8 of 31) | −1.09% (4 of 21) |
| **payoff of all trips** | **+1.71%** | **−0.26%** | **−1.19%** |
| of it: the same number of days out, at random dates | +0.62% | −0.74% | −0.60% |
| of it: the timing of the alarm (t) | +1.09% (2.1) | +0.48% (0.9) | −0.59% (−1.2) |
| at the alarm: inflation / 3-month bill / 10-year above the bill, % | 5.3 / 6.5 / 1.1 | 3.0 / 4.7 / 1.8 | 2.2 / 0.6 / 1.6 |

<!-- /table -->

*My reading, not a measurement:* when inflation ran at 5% the Fed raised rates in long runs to catch up with it, and a jump
of the 10-year yield was the first leg. With inflation at 2% and the Fed announcing its steps, a jump is mostly a higher
premium asked for long bonds, and that is given back.

**2. Nothing at the alarm told which ones would pay.** Eight states were tried on the old sample and twelve on the new one.

*Would the Fed follow?* Before 1990, when that decided the payoff, no state told. It followed 26 of 51 alarms with rising
inflation and 18 of 39 without, 20 of 40 after a quarter of rising short rates and 24 of 50 without. The widest gap is a 2-year
yield that rose at least as much as the 10-year: 17 of 23 against 7 of 16, from 1977. Chance gives one split such a gap one time
in eleven, and eight were tried. From 1990 to 2002 rising short rates did tell, 5 of 10 against 2 of 28 (one time in 125 by
luck). But those alarms lost more than the others, −0.83% against −0.06%.

*Would the trip pay?* The state that splits the payoffs best is a flat curve, +2.47% against +0.84% before 1990 and +0.11%
against −0.40% from 1990 to 2002. Even that is weak. Deal the payoffs out to the alarms at random, and the best of six splits (the five fixed states, and
whether the 2-year yield led the rise) looks as good one time in ten. For the best of the nine since 2012 it is three times
in ten.

<!-- table:states -->

| at the alarm: on / off | payoff, 1963 to 1989 | payoff, 1990 to 2002 | payoff, 2012 to 2021 | the Fed followed, 1963 to 1989 |
|---|---|---|---|---|
| inflation higher than a year earlier | +2.65% (28 of 51) / +0.48% (14 of 39) | −0.79% (4 of 18) / +0.20% (7 of 21) | −1.27% (1 of 16) / −1.06% (3 of 10) | 26 of 51 / 18 of 39 |
| 3-month bill up 0.25 points or more in 63 sessions | +1.26% (18 of 40) / +2.07% (24 of 50) | −0.83% (3 of 10) / −0.06% (8 of 29) | −1.19% (0 of 6) / −1.19% (4 of 20) | 20 of 40 / 24 of 50 |
| 10-year less than 1 point above the bill (flat curve) | +2.47% (26 of 48) / +0.84% (16 of 42) | +0.11% (4 of 11) / −0.40% (7 of 28) | −1.30% (1 of 4) / −1.17% (3 of 22) | 22 of 48 / 22 of 42 |
| yield at its highest in a year | +4.35% (10 of 13) / +1.26% (32 of 77) | −2.11% (1 of 5) / +0.01% (10 of 34) | −1.91% (0 of 1) / −1.16% (4 of 25) | 5 of 13 / 39 of 77 |
| half of the month's rise or more in its last week | +2.02% (21 of 39) / +1.47% (21 of 51) | −0.35% (5 of 21) / −0.15% (6 of 18) | −1.94% (2 of 14) / −0.32% (2 of 12) | 15 of 39 / 29 of 51 |
| inflation above 4% (added) | +2.02% (26 of 52) / +1.28% (16 of 38) | −0.29% (2 of 7) / −0.25% (9 of 32) | −0.31% (0 of 3) / −1.30% (4 of 23) | 27 of 52 / 17 of 38 |
| inflation above 4% and above the bill (added) | +2.17% (10 of 22) / +1.56% (32 of 68) | −2.59% (0 of 1) / −0.20% (11 of 38) | −0.31% (0 of 3) / −1.30% (4 of 23) | 11 of 22 / 33 of 68 |
| the rule on the ordinary 10-year yield is out too |  |  | −0.73% (4 of 17) / −2.05% (0 of 9) |  |
| expected inflation (breakeven) fell over the month |  |  | −1.68% (1 of 11) / −0.82% (3 of 15) |  |
| SPY fell over the month |  |  | −2.83% (0 of 4) / −0.89% (4 of 22) |  |
| 2-year yield up at least as much as the 10-year over the month (from 1977) | +1.28% (8 of 23) / +1.50% (8 of 16) | −0.07% (2 of 12) / −0.35% (9 of 27) | −0.95% (1 of 8) / −1.29% (3 of 18) | 17 of 23 / 7 of 16 |
| the Fed was buying bonds |  |  | −1.38% (2 of 9) / −1.08% (2 of 17) |  |

<!-- /table -->

*Payoff of a trip at 10% volatility with the state on, then off; trips that paid in brackets.*

**3. Bonds began to pay for being held.** One 10-year Treasury earned nothing over cash from 1963 to 1989 and 4.2% a year from
1990 to 2002; IEF earned 3.8% a year in the days of the second look. So a day out used to be free and now costs. The same
number of days out at random dates would have made +0.62% a trip before 1990 and lost 0.60% since 2012. Of the 2.9 points
between the payoffs of the two eras, 1.2 are this premium and 1.7 are the alarm's lost timing.

**4. What the four that paid had came after the alarm.** Outside the stretches that gave the idea, the real yield rose on by
0.22 points in the four trips that paid, and topped 24 sessions after the alarm. In the twenty that lost it rose on by 0.05
and topped after three; in seven of them it never closed above the alarm's level again. Two of the four paid 0.01% of the
book, so only May 2015 and September 2018 earned real money. On a yield with no memory about 9 trips of 26 pay before income
is counted. Here 4 did, and chance gives so few one time in fifty.

<!-- table:groups -->

| medians, but for the first two lines | paid | lost | touch a stretch that gave the idea |
|---|---|---|---|
| trips | 4 | 20 | 3 |
| mean payoff, all days counted, % of the book | +0.32 | −0.57 | +0.83 |
| sessions out | 36 | 12 | 29 |
| the real yield rose on by, points | +0.22 | +0.05 | +0.21 |
| sessions from the alarm to its top | 24 | 3 | 14 |
| real yield when the rule went back in, against the alarm, points | +0.12 | −0.09 | +0.13 |
| 10-year yield, the same | +0.06 | −0.08 | +0.29 |

<!-- /table -->

The three columns hold 27 trips, not 26. The trips of 2013 and 2018 in the last one paid only through the days that gave the
idea; what is left of them without those days lost, and that is what counts among the 22. Nothing is left of the 2021 trip.

The average loss of 0.41% of the book is 0.26 from the real yield falling back, 0.09 from income given up and 0.06 from the
rest, all of it in March 2020. That trip was no rate shock: the real yield had risen 0.46 points in a month while the ordinary
10-year yield had fallen 0.57. Holders were selling TIPS and credit for cash, until the Fed stepped in. Without it the average
loss is 0.20%: 0.16 from the real yield, 0.09 from income, less 0.05 from the rest.

Every trip, in % of the book, yields in points. A star marks a trip that touches one of the three stretches; its payoff here
counts all its days. The three parts add up to the payoff, but for 0.12 in March 2020: the total compounds. Three trips are drawn
day by day in section 2.

<!-- table:each -->

| alarm | sessions out | real yield, month before | 10-year yield, month before | real yield rose on by | real yield at the return | 10-year yield at the return | 3-month bill, 63 sessions later | payoff | Treasuries | TIPS | credit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 21 Aug 2012 | 5 | +0.24 | +0.33 | 0.00 | −0.23 | −0.16 | −0.03 | −0.55 | −0.11 | −0.34 | −0.09 |
| 4 Jan 2013 | 12 | +0.27 | +0.29 | 0.00 | −0.11 | −0.07 | −0.01 | −0.19 | −0.07 | −0.11 | −0.01 |
| 30 Jan 2013 | 4 | +0.20 | +0.29 | 0.00 | −0.01 | +0.01 | −0.02 | **+0.01** | 0.00 | −0.03 | +0.04 |
| 6 May 2013 * | 53 | +0.17 | 0.00 | +1.17 | +0.79 | +0.70 | −0.01 | **+1.53** | +0.32 | +0.68 | +0.54 |
| 16 Aug 2013 | 23 | +0.22 | +0.25 | +0.24 | −0.13 | −0.08 | +0.03 | −0.46 | −0.09 | −0.15 | −0.22 |
| 21 Nov 2013 | 30 | +0.27 | +0.26 | +0.20 | +0.10 | +0.17 | −0.03 | **+0.01** | +0.08 | +0.13 | −0.20 |
| 10 Sep 2014 | 21 | +0.20 | +0.06 | +0.17 | −0.07 | −0.20 | +0.01 | −0.37 | −0.29 | −0.07 | −0.01 |
| 14 Nov 2014 | 10 | +0.18 | +0.20 | +0.10 | 0.00 | −0.10 | 0.00 | −0.09 | −0.13 | +0.04 | 0.00 |
| 18 Feb 2015 | 21 | +0.24 | +0.37 | +0.09 | −0.17 | −0.09 | 0.00 | −0.28 | −0.17 | −0.17 | +0.05 |
| 5 May 2015 | 42 | +0.22 | +0.24 | +0.38 | +0.18 | +0.11 | +0.06 | **+0.52** | +0.06 | +0.12 | +0.33 |
| 12 Nov 2015 | 11 | +0.23 | +0.26 | 0.00 | −0.16 | −0.11 | +0.16 | −0.43 | −0.11 | −0.24 | −0.08 |
| 15 Nov 2016 | 33 | +0.27 | +0.43 | +0.33 | +0.06 | +0.23 | −0.01 | −0.07 | +0.18 | −0.06 | −0.20 |
| 10 Mar 2017 | 16 | +0.20 | +0.20 | +0.04 | −0.18 | −0.23 | +0.27 | −1.06 | −0.30 | −0.39 | −0.38 |
| 16 May 2017 | 11 | +0.20 | +0.10 | 0.00 | −0.11 | −0.12 | +0.12 | −0.49 | −0.14 | −0.21 | −0.14 |
| 3 Jul 2017 | 12 | +0.18 | +0.10 | +0.06 | −0.10 | −0.08 | +0.03 | −0.42 | −0.11 | −0.09 | −0.23 |
| 5 Oct 2017 | 19 | +0.18 | +0.26 | +0.08 | 0.00 | +0.02 | +0.33 | −0.04 | +0.03 | −0.07 | 0.00 |
| 31 Jan 2018 * | 29 | +0.16 | +0.30 | +0.21 | +0.13 | +0.09 | +0.40 | **+0.66** | +0.12 | +0.18 | +0.36 |
| 2 May 2018 | 17 | +0.13 | +0.24 | +0.15 | +0.04 | −0.04 | +0.17 | −0.15 | −0.09 | +0.02 | −0.09 |
| 2 Aug 2018 | 11 | +0.14 | +0.13 | 0.00 | −0.07 | −0.11 | +0.30 | −0.30 | −0.14 | −0.15 | −0.01 |
| 19 Sep 2018 | 43 | +0.13 | +0.18 | +0.24 | +0.14 | −0.02 | +0.21 | **+0.76** | −0.04 | +0.31 | +0.49 |
| 28 Nov 2018 | 2 | +0.13 | −0.02 | 0.00 | −0.08 | −0.05 | +0.03 | −0.17 | −0.06 | −0.15 | +0.04 |
| 16 Sep 2019 | 17 | +0.21 | +0.31 | +0.04 | −0.07 | −0.25 | −0.39 | −0.59 | −0.39 | −0.13 | −0.07 |
| 18 Mar 2020 | 7 | +0.46 | −0.57 | +0.07 | −0.77 | −0.46 | −0.02 | −5.60 | −0.81 | −2.53 | −2.14 |
| 26 Feb 2021 * | 21 | +0.43 | +0.49 | +0.15 | +0.08 | +0.29 | −0.02 | **+0.31** | +0.22 | +0.02 | +0.07 |
| 27 Aug 2021 | 9 | +0.16 | +0.08 | +0.10 | +0.03 | +0.04 | +0.01 | 0.00 | +0.03 | −0.01 | −0.02 |
| 29 Sep 2021 | 17 | +0.24 | +0.23 | 0.00 | −0.16 | +0.11 | +0.02 | −0.03 | +0.12 | −0.23 | +0.08 |
| 10 Dec 2021 | 9 | +0.19 | +0.03 | +0.04 | −0.01 | +0.02 |  | −0.16 | 0.00 | −0.08 | −0.08 |

<!-- /table -->

**5. Neither the funds nor the real yield is to blame.** IEF is the old sample's bond in a fund, and by itself it failed as
well: 7 of 26 trips paid, −0.64% on average ($t$ −2.8). The old sample had stopped paying in 1990, with the same bond and the
same ordinary yield. And since 2012 the ordinary yield fell back after the alarms like the real one. Acting only when the
rule on the ordinary yield was out too would have cut the loss without turning it (17 trips, −0.16% of the book, 4 paid), and
would have thrown out the best trip of all, May 2013. What the funds do change is where the risk sits: TIP holds 22% of the
book and 47% of its bonds' yield risk, while HYG has none.

<!-- table:holdings -->

| fund | share of the book at the alarm | % for +1 point of real yield | share of the bonds' yield risk | over cash, % a year | stepping out of it paid | share of the loss |
|---|---|---|---|---|---|---|
| TIP | 22% | −7.2 | 47% | +3.6 | −0.83% (5 of 26) | 45% |
| EMB | 5% | −3.2 | 5% | +5.4 | −0.78% (10 of 26) | 11% |
| LQD | 6% | −7.2 | 14% | +5.8 | −0.87% (5 of 26) | 15% |
| TLT | 3% | −17.8 | 14% | +8.6 | −1.70% (6 of 26) | 11% |
| HYG | 6% | +1.0 | −2% | +4.6 | −0.31% (12 of 26) | 3% |
| IEF | 6% | −7.7 | 15% | +3.8 | −0.64% (7 of 26) | 9% |
| SHY | 25% | −0.9 | 7% | +0.5 | −0.08% (7 of 26) | 5% |
| 10-year Treasury, 1963 to 1989 |  |  |  | 0.0 | +0.53% (40 of 90) |  |
| 10-year Treasury, 1990 to 2002 |  |  |  | +4.2 | −0.28% (11 of 39) |  |

<!-- /table -->

*Third column: what the fund does on average when the real yield rises by one point and expected inflation stays, fitted on
the days of the second look. Sixth column: % of the fund or the bond itself, unscaled. Times the fund's share of the book it is
the trip in the scope table (TIP: −0.83% times 22% is −0.18%). The table of eras has the same Treasury at 10% volatility.*

### Scope comparison

**No other choice pays.** The rule sold all seven bond funds. Below are the same 26 alarms, days and costs with another choice of
what is sold, and of what is done with it:

<!-- table:scope -->

| what the rule acts on | share of the book traded | payoff a trip (paid) | without March 2020 | after 1x cost | after 3x cost | at 10% volatility | Sharpe held / with the rule |
|---|---|---|---|---|---|---|---|
| **all seven bond funds (the rule as recorded)** | 75% | −0.41% (4 of 26) | −0.20% | −0.44% | −0.49% | −1.19% | 0.80 / 0.39 |
| only Treasuries (SHY, IEF, TLT) | 34% | −0.10% (7 of 26) | −0.07% | −0.12% | −0.14% | −1.04% | 0.70 / 0.39 |
| only TIPS (TIP) | 22% | −0.18% (5 of 26) | −0.09% | −0.19% | −0.21% | −1.26% | 0.66 / 0.22 |
| only credit (LQD, HYG, EMB) | 19% | −0.12% (6 of 26) | −0.04% | −0.13% | −0.14% | −0.62% | 0.56 / 0.31 |
| all seven, sell only half | 37% | −0.20% (4 of 26) | −0.10% |  | −0.25% |  |  |
| keep all seven, sell IEF short against them | 34% | −0.22% (7 of 26) | −0.17% |  | −0.26% |  |  |
| the whole book, stocks and commodities too (sandbox) | 87% | −0.44% (5 of 26) | −0.19% | −0.47% | −0.55% | −0.95% | 0.70 / 0.35 |

<!-- /table -->

*How to read it.* In % of the book a small part loses little because it is small. At 10% volatility all are on one scale:
Treasuries ($t$ −3.1) and TIPS (−2.7) lose as much as the whole (−2.8), credit half as much and not clearly (−1.3). Nothing
pays, before or after cost. The Sharpe ratios are before cost and on the days that count, without the three stretches that gave the
idea. On every day to November 2021, and after cost, the plain book's was 0.53, not 0.70. Selling half halves the loss. Keeping the bonds and selling IEF against them loses too, and saves
only part of the cost.

**The whole book does no better ($t$ −2.0).** At an alarm stocks and commodities are only 6% of the money each, because the book
gives them the same risk as the calmer bonds. Selling the stocks too cost 0.04% a trip (8 of 26 paid), selling the commodities
made 0.01% (13 of 26). Both are noise beside the bonds. The review's nine jumps to 2021, whose dates were set afterwards, say the
same: stocks made money in seven, commodities lost in eight, and all three bond groups lost in every one. A rule that sells
stocks as well sells the part that held up.

<!-- table:jumps -->

| jump of the real yield, dated afterwards | points | stocks | commodities | Treasuries | TIPS | credit | whole book, after cost |
|---|---|---|---|---|---|---|---|
| 6 Dec 2012 to 5 Sep 2013 | +1.79 | +0.62 | −0.29 | −0.71 | −1.46 | −0.68 | −2.6 |
| 25 Oct 2013 to 24 Dec 2013 | +0.46 | +0.10 | −0.19 | −0.30 | −0.47 | −0.02 | −0.9 |
| 15 Aug 2014 to 18 Sep 2014 | +0.45 | +0.03 | −0.24 | −0.26 | −0.62 | −0.22 | −1.3 |
| 30 Jan 2015 to 16 Mar 2015 | +0.42 | +0.34 | −0.24 | −0.47 | −0.76 | −0.24 | −1.4 |
| 17 Apr 2015 to 16 Dec 2015 | +0.86 | −0.64 | −1.13 | −0.37 | −1.07 | −1.03 | −4.3 |
| 8 Jul 2016 to 16 Dec 2016 | +0.80 | +0.47 | −0.17 | −1.35 | −1.07 | −0.45 | −2.6 |
| 8 Sep 2017 to 8 Nov 2018 | +0.92 | +0.76 | −0.20 | −0.78 | −0.68 | −0.33 | −1.2 |
| 6 Mar 2020 to 19 Mar 2020 | +1.19 | −1.43 | −1.24 | −0.45 | −2.45 | −4.85 | −10.0 |
| 6 Aug 2020 to 18 Mar 2021 | +0.52 | +0.74 | +0.34 | −0.80 | −0.15 | −0.32 | −0.3 |
| **average** |  | **+0.11** | **−0.37** | **−0.61** | **−0.97** | **−0.90** |  |
| jumps with a loss |  | 2 of 9 | 8 of 9 | 9 of 9 | 9 of 9 | 9 of 9 |  |

<!-- /table -->

*% of the plain book, weight times return, before cost; last column the whole book after cost.*

**Nor do the settings the card had fixed by assumption.** The signal, the window and the way back in had never been compared. Each
was now run once:

<!-- table:tried -->

| what is changed | sessions out | payoff a trip (paid) | without March 2020 | after 3x cost | at 10% volatility (t) | Sharpe held / with the rule |
|---|---|---|---|---|---|---|
| **the rule as recorded** | 16 | −0.41% (4 of 26) | −0.20% | −0.49% | −1.19% (−2.8) | 0.80 / 0.39 |
| the ordinary 10-year yield as the signal | 19 | −0.19% (6 of 26) | −0.19% | −0.27% | −0.85% (−1.6) | 0.80 / 0.65 |
| a window of 10 sessions, not 21 | 8 | −0.23% (9 of 50) | −0.21% | −0.32% | −0.97% (−3.7) | 0.80 / 0.36 |
| a window of 42 sessions, not 21 | 30 | −0.49% (1 of 14) | −0.24% | −0.57% | −1.56% (−3.5) | 0.80 / 0.55 |
| back in after 21 sessions, whatever the yield does | 21 | −0.36% (7 of 23) | −0.09% | −0.44% | −0.84% (−1.4) | 0.80 / 0.53 |

<!-- /table -->

![Average payoff of a trip for the recorded rule and eight other choices, at 10% volatility](report/choices.png)

*One dot per choice: the average payoff of a trip at 10% volatility, over cash, before cost, with two standard errors either way.
Black: the recorded rule. Linear scale. To the right of zero stepping out would have paid.*

*How to read it.* The shorter window rings twice as often and pays 9 times in 50 ($t$ −3.7 at 10% volatility). The longer one rings
14 times and pays once. The ordinary yield loses least, because it never rang in March 2020, and it still loses in 20 of 26
trips. Coming back after 21 sessions whatever the yield does loses 0.09% a trip without March 2020, a little less than a month
out at any date costs (0.16%): the alarm adds next to nothing there. So the loss does not hang on the signal, the window or the
way back in that I had picked. The threshold, one normal month's move, is the one setting still not varied.

**How these runs were made.** The whole book and the four settings are training-period sandbox runs (DX136), allowed on
2026-12-13. What each changes, what I expected (a loss, five times) and what would have counted as promising were committed in
3ed8f72b before the first run: a gain after three times the cost, with March 2020 and without it, and an average at least one
standard error above zero. None qualified. Each was made once, and each is a line in [sandbox_log.jsonl](sandbox_log.jsonl)
([sandbox.py](sandbox.py), every trip in [sandbox_trips.csv](data/sandbox_trips.csv)). They are neither looks nor trials, and the
ledger is not touched. The price: these ten years cannot confirm anything on this signal any more. The card is marked
`confirmation: holdout_only`.

**How many versions have been read by now.** Eleven on the book's own years: the recorded rule, five other ways to sell (cut from
returns the looks had read) and the five sandbox runs. On top, twelve states at the alarm, each split in two (the table under
cause 2). Every average is a loss. The only number above zero is a part of the whole-book run: the commodities alone, +0.01% a trip and
nothing after three times the cost.

### What to add

Two ideas, ranked. Each would be a new card in this card's family, marked as derived after the results and
`confirmation: holdout_only`: its verdict is read on data from 2022 on, in one run, with a power estimate written first, and no
screen before the repo rule for a derived card is in. The recorded rule is not run again.

**First: size the bonds as one bet, always, and stop timing them.**

- *Mechanism.* Treasuries, TIPS and credit are three names for one risk when the real yield jumps: all three lost in nine
  jumps of nine. Equal risk by group gives that one risk three fifths of the budget. No alarm can say which jump goes on, and
  a smaller position needs no alarm.
- *What it changes.* One risk budget for the three groups, measured by their loss per point of real yield, and short TIPS in
  place of TIP.
- *Rough prior: one in five* that it beats the plain book at equal volatility after cost, a judgement. Against it: the plain
  book earned 1.6% a year over cash to 2021, and its bonds brought 1.4 of that before cost, so a smaller share costs return in
  calm years. This is not a chance to pass a formal review, which is far smaller for any book judged on these same years
  (`base_book_v1`: under 0.1%, DX126).
- *Needs.* A short TIPS fund, which is not in the lake, and shocks from before 2003 or from abroad. The years from 2022 on, which
  the rule for derived cards names as the judge, are no fair one here: everyone knows what bonds did in 2022, and a book with
  fewer of them had to do better. So it should have to hold on the other shocks as well.
- *Together with [IDEA-090](../../reports/IDEAS.md#idea-090).* That card (planned, not run) sizes LQD, HYG, EMB and TIP for a rush
  for cash and names a rate shock as the case it cannot see. These funds carry both risks, so their size should be set once.
- *Only for a book that holds them.* The book frozen for the years 1970 to 1992 has stocks, a 10-year Treasury,
  commodities and trend. Without TIPS and credit there is nothing left to decide here.

**Second: act on an alarm only when the curve is flat.**

- *Mechanism.* It works on the third cause, the price of a day out. With a steep curve one leaves bonds in the months that pay
  best: a wide spread tends to be followed by falling long yields ([Campbell and Shiller,
  1991](https://www.nber.org/papers/w3153)). With a flat one little is given up. It does not say what the Fed will do: that
  followed 22 of 48 alarms with a flat curve and 22 of 42 without.
- *What it changes.* The same alarm and the same way back, but no action when the 10-year yield is one point or more above
  the bill.
- *Rough prior: a pass probability of about 0.07*, under the 0.10 line. It is the only one of the seven states with the
  expected sign in both old eras, with an information ratio of 0.74 before 1990 and 0.14 to 2002; the prior takes the second.
  Since 2012 it has four cases. With March 2020 they lost more than the others, without it they came out even (0.00% of the
  book, against −0.23%).
- *Needs.* A look abroad without a trial first. Long-bond futures of the UK (from 1983), Canada (1993), Japan and Germany are
  in the lake; their short rates are free at FRED and need a pull.
- *A known cost.* The curve was steep at the start of 2022, so this rule would have stayed in bonds then.

**Considered and dropped, with the number that drops it:**

- *Forecast the Fed.* Told in advance which alarms it would follow, the rule still loses in the book's years: information
  ratio 0.86 before 1990, 0.29 to 2002, −0.54 since 2012.
- *Turn the rule round and buy after the jump.* Before 1990 that lost 1.7% a trip. Since 2012 half of its gain is March 2020,
  and half of the rest comes in the first week: 0.10% of the book, against a cost of 0.09% at three times the price.
- *Sell one group only, half, or the whole book; hedge with IEF; take the ordinary yield as the signal or ask it to confirm;
  another window; a fixed time out.* All lose, as shown above.

**Too few events to tell what would work.** Of the 26 trips the Fed followed four, and four began with a flat curve. These
numbers can say that this rule failed and why the old years do not carry over; they cannot pick its successor. More settings
on the same ten years would not change that. More markets would: four countries with about three alarms a year each, as in the
US, add more cases in three years than the book has had in ten.
