# EDA — IDEA-092: step out of bonds while the real yield jumps

*2026-12-13 · researcher event-flows, goal G119, theme rate-shock · plan: [eda_plan.md](eda_plan.md), committed before any
data (a2eee3b4, amended in 01ca9575 and 46418b01) · notebook: [eda.ipynb](eda.ipynb), which rebuilds the saved numbers and
checks them against the files · code: [checks.py](checks.py), [report.py](report.py)*

**The owner's go:** "都跑" (run all of it), typed in the researcher's session on 2026-12-13 at 08:18 SGT, in answer to
whether IDEA-092's EDA should run now.

The same text with hover and zoom: [report/index.html](report/index.html) (download it and open it in a browser).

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

### When each number was made

| what | kind | made on | data to |
|---|---|---|---|
| First look, the 10-year Treasury: [p7_looks.json](p7_looks.json), signal ledger row 55 | new analysis, run once | 2026-12-13 | 2002-12-30, from 1963 |
| Second look, the plain book's bond funds: same file, ledger row 56 | new analysis, run once | 2026-12-13 | 2021-12-31, from March 2012 |
| Checks on yields, volatility, futures positions and weights: [eda_results.json](eda_results.json), [panels.json](data/panels.json) | new analysis | 2026-12-13 | 2025-09-30 |
| **plain book**: five risk-parity sleeves without a trend gate, the ungated arm of `cond_thresh_disp_gate_track_a_rp` | re-read of a recorded run's saved weights and prices, no new backtest | run 2026-11-05, re-read 2026-12-13 | 2025-03-25 |
| **recorded book**: the same sleeves with the trend gate, `rp_trend_book_v1`, run `d8cba4eb` | re-read of a recorded run's saved weights, no new backtest | run 2026-11-04, re-read 2026-12-13 | 2025-03-25 |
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
   Most of the first move is given back, and the rule sells right after the first move.
3. **The bonds have to be sized, not timed.** This is the third rule that sells bonds after bad news and the third with the
   wrong sign: the 12-month trend of IEF ([IDEA-086](../../reports/IDEAS.md#idea-086), $t$ −0.82), the VIX curve on credit and
   TIPS (IDEA-089, 0.32% lost per alarm over 33 alarms), now the real yield. What is left needs no forecast: how many bonds
   the book may hold as one group.
4. **What I would not try again.** Other windows or thresholds of this rule: each is a new trial on the same ten years, and
   the reason for the loss, that rises end quickly, does not depend on them. Nor the opposite rule, for the reason below.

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
  days imply. Our rule waits a full day, but any daily rule on those years looks a little better than it was. Goal G127
  reads the same yields for 1970 to 1992; its design was frozen first and nothing here changes it.
- **Alarms inside a fall of yields paid worst.** With the 10-year yield still more than half a point below its level of three
  months before, nine trips of the old years lost 0.56% on average, against a gain of 1.24% on the other 120. In the new
  years there was one such alarm, March 2020.

### What happens next

1. **The card is closed.** The lead decided it on 2026-12-13 (section 8). Nothing on this rule waits for data, a
   trial slot or money.
2. **Two design questions for the rebuilt base book (`base_book_v1`)** come from the review, and this result is one more
   reason for them: cap its four bond sleeves as one group, and hold short TIPS in place of TIP. Neither needs a forecast.
   They belong before that book's first run; short TIPS funds are not in the lake.
3. The theme rate-shock has no card left, so its close memo is next.

## 1. Economic logic

The chain of the card, and what became of each link:

- **Who:** holders who sell on a rule after the price has moved. *Not seen:* the two groups we can watch buy after the alarm.
- **Pressure:** their selling keeps bonds under pressure for one to three months. *Not seen:* volatility does not rise, and
  mortgage bonds become only a little more sensitive to yields.
- **Trace:** a rise larger than a normal month's move marks the start. *Half true:* it finds the jumps in time, but the rises
  it finds go on for no longer than those of a yield with no memory.
- **Returns:** bonds then earn less than cash. *True before 1990, false in the years the book has existed.*

What made the rule pay before 1990 is not settled here. If it had been the Fed moving in steps, alarms during a hiking cycle
should have paid much more than the others; they paid +1.42% against +0.99%. The late sellers of the card cannot be checked
for those years, because the futures reports start in 2006.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** who_slow_holders_sell (who), pressure_volatility_rises (pressure), look_core_bonds (returns), nominal_matches_real (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_slow_holders_sell` | who | Asset managers and leveraged funds cut their net long Treasury futures after an alarm | 8-week median change at or above zero | **refuted** — median change in standard deviations of all such changes; a futures short of a leveraged fund may be the other side of a cash bond | both, 8 weeks 0.26, alarms 56, share of alarms with a cut 0.38, both, any 8 weeks -0.04, both, 4 weeks 0.37, both, 13 weeks 0.21, asset managers, 4 weeks 0.2, asset managers, 8 weeks 0.07, asset managers, 13 weeks 0.17 |
| `who_weight_at_stake` | who | The books still hold the three sleeves when the alarm comes | gated book: median weight under 10% of NAV | holds — the gated book from 2005-09, the plain core from 2012-03, both to 2025-03 | gated book, median weight 0.352, quartiles 0.215 to 0.534, gated book, all days 0.368, alarms with under 5% 0.09, alarms 58, plain core, median weight 0.76, plain core, alarms 40 |
| `pressure_mortgage_extension` | pressure | Mortgage bonds behave like longer bonds after the alarm | median ratio of the slopes at or below 1.0 | undecided — slope = % return of MBB for a rise of one percentage point in the 10-year yield on the same day | median ratio 1.05, quartiles 0.89 to 1.21, share of alarms above 1 0.6, median slope before -3.99, median slope after -4.02, alarms 52 |
| `pressure_volatility_rises` | pressure | Bond volatility is higher after the alarm, so volatility-targeted holders must cut | median ratio at or below 1.0 in either period | **refuted** — volatility of the 10-year yield over 21 sessions after the alarm against 63 sessions before the rise | 1963 to 2002, median ratio 0.9, alarms then 129, 2004 to 2025, median ratio 1.01, alarms since 63, implied volatility since 2010, median ratio 1.07, alarms with implied volatility 44 |
| `trace_early_enough` | trace | The alarm comes while a good part of the jump is ahead | fewer than 15 of 29 jumps seen, or median share gone above 67% | holds — jumps of 0.40 points or more in the 10-year real yield since 2005, dated with hindsight | jumps 29, seen 22, already out at the low 1, median sessions from the low 19, median share of the rise gone 0.42, fixed 0.25-point sign of the review 25 seen, 0.49 gone |
| `trace_round_trips` | trace | The alarm marks shocks, not every wiggle | more than 6 alarms a year, or out on more than 45% of sessions | undecided — a yield with no memory gives 3.3 alarms a year, 20 sessions, 30% out, 9% (simulated, plan §6) | alarms, 2004 to 2025 63, a_year, 2004 to 2025 2.9, median_sessions_out, 2004 to 2025 18, share_of_sessions_out, 2004 to 2025 0.225, new_alarm_within_10, 2004 to 2025 0.145, alarms, 1963 to 2002 129, a_year, 1963 to 2002 3.23, median_sessions_out, 1963 to 2002 22, share_of_sessions_out, 1963 to 2002 0.343, new_alarm_within_10, 1963 to 2002 0.102 |
| `look_old_treasuries` (P7) | returns | The 10-year Treasury earns less than cash after the alarm, in years no episode came from | slope at or below zero | holds — 1963 to 2002, every position at 10% volatility | slope, bp a day 6.02, t 3.78, p 0, p against shifted states 0.002, round trips 129, mean payoff % 1.11, t of the payoffs 2.72, p of the payoffs 0.004, information ratio 0.63 |
| `look_core_bonds` (P7) | returns | The plain core's own bond sleeves do the same, with the real yield as the signal | slope at or below zero | **refuted** — March 2012 to 2021, without the review's three stretches, in % of the book | slope, bp a day -2.14, t -1.98, p 0.976, p against shifted states 0.999, round trips 26, mean payoff % -0.41, t of the payoffs -1.87, p of the payoffs 0.963, information ratio -0.8, mean payoff % after 3x cost -0.494, slope with the three stretches, bp a day -1.17 |
| `fail_reversal` | failure:rates_falling | An alarm inside a falling trend of yields is the false one | — (reported) | undecided — reported: share of alarms within 63 sessions after a falling-rates day | all alarms 0.4, alarms 192, 1960s 0.10 of 30, 1970s 0.44 of 34, 1980s 0.50 of 26, 1990s 0.55 of 33, 2000s 0.62 of 24, 2010s 0.20 of 25, 2020s 0.40 of 20 |
| `fail_dash_for_cash` | failure:vol_spike | In a dash for cash more of the jump is over when the alarm comes | — (reported) | undecided — reported: the split by the VIX was already known from the review | alarms during a volatility spike 0.1, alarms 63, jumps that began with the VIX above its three-month value 8, share gone in those 0.27, never seen of those 4, other jumps 18, share gone in the others 0.47, never seen of the others 3 |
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
| volatility spike (VIX above 1.5 times its 21-session low) |  | −2.87% (2) |
| not: volatility spike (VIX above 1.5 times its 21-session low) |  | −0.20% (24) |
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

**Same deepest fall, 10%,** the owner's line.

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
| a dash for cash that the Fed ends · `vol_spike` | more of the jump is gone when the alarm comes | mixed: of 8 jumps that began with the VIX above its three-month value, 4 raised no alarm and one began with the rule already out; in the other three 17%, 27% and 94% was gone (the other 18 jumps: 47% at the median) | new years −2.87% (2) against −0.20% (24) |
| the Fed buys bonds · `qe_expanding` | fewer alarms | yes: 2.4 a year against 3.2, out on 19% of sessions against 24% | new years −0.75% (9) against −0.23% (17) |
| a slow, announced rise · `hiking_cycle` | at least 1.5 times as many alarms and quick returns | no: since 2004, 3.5 alarms a year against 2.8, quick new alarms after 2 of 10 against 7 of 53 | old years +1.42% (37) against +0.99% (92) |

In the first row the share counts alarms within three months after such a state, the payoff only alarms on a day in it. The
plan counted 19 other jumps in the second row. One of them, November 2007, began eight days before the three-month VIX
starts in our data, so 18 are left. No trip of 2012 to 2021 counts as a hiking cycle: the rate rises of 2015 to 2018 were
slower than the proxy's 0.75 points in six months.

## 5. Spec choices

None proposed. For the record: the condition harness would also have needed a daily gate on a monthly book. How the counts
move with the window and the threshold is in the row `filter_counts`; no return was read for any other setting.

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

Both stop before the holdout, ran once, in this order, after goal G127's design was committed (86e0398e). The third look the
rules allow stays unspent. The rows `round_trips_read_again` and `what_a_test_would_need` read these two looks' saved files
and are not new looks.

## 8. Conclusion

Recommendation: close
Reason: in the book's own years the rule paid on 4 of 26 alarms and cost 0.41% of the book on average (P7-2 refuted, $t$ −1.98), which closes the card by the rule the plan fixed before any data; the first look held ($t$ 3.78), but on nominal yields and only through alarms before 1990; the late sellers the card relies on are not seen; and the rebuilt base book already holds the idea through its one-month trend (87% overlap).
Concluded: 2026-12-13
Lead decision: close (lead, 2026-12-13). The second look fails in the book's own years ($t$ −1.98, 4 of 26 trips paid); the first look's gain comes only from alarms before 1990 and rests on nominal yields; and the rule cost 0.41% of the book on average.
