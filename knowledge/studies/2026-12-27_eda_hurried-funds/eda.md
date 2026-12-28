# EDA — IDEA-117 do hurried funds pay commodity hedgers

*Run 2026-12-28 (goal G315) · positions to 2025-09-30, everything beside a price to 2021-12-31 · plan: [eda_plan.md](eda_plan.md) · added table: [joint_falls_plan.md](joint_falls_plan.md) · checked by a second program: [second_reading.md](second_reading.md)*

**End word: worth a return.** That is a recommendation to ask, not a release: no price move after a report could be used has been read, in any form. **For IDEA-061:** it moves, but the longer history is missing; the word of 2026-12-22 not to run it stands.

Numbers made from the CME files (cost, price share, holes) stay on the owner's Mac. Here they are words.

## 1. Economic logic

Funds follow a rule and must trade this week. Somebody has to take the other side at short notice, and may be paid for it. The data support the first half: producers take 59% of what funds trade in the weeks we would act on. They correct the second half: **it is mostly a story about grains and livestock**. In energy and metals producers take about two fifths, and swap dealers and other large traders take the rest.

## 2. Implications: results

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** enough_pairs_beside_a_heavy_lean (slow_lean).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `data_suffice` | trace | positions, scale, price move and release day are there together in nearly every week | below 0.80 over the ten years in two or more classes | holds |  |
| `who_takes_the_other_side` | who | in clear weeks producers and merchants take most of what funds trade | PM share below 0.5 over the whole period | holds — producers have less than half in energy, metals | PM 0.589, PM before 2018 0.587, PM from 2018 0.566, PM funds buying 0.582, PM funds selling 0.595, PM without grains 0.501, SD 0.15, OR 0.232, NR 0.0293, pairs 431 |
| `hurry_is_over` | trace | the funds have mostly finished when we would hold | $C_2$ above 0.25 over the whole period | holds | C2 0.0233, C2 before 2018 0.0173, C2 from 2018 0.0385, C2 without grains 0.024, C1 0.253, C3 -0.0434, C4 -0.0301, pairs 431 |
| `can_pay_cost` | returns | the published 0.30% is at least twice the cost of one round trip of the pair | cost above 0.30% in 2018 to 2021 | holds — by class: energy holds, metals holds, grains undecided, livestock too few pairs; above the line for holding: grains; no spread was measured, so holds means not ruled out |  |
| `not_only_last_weeks_price` | failure:price_only | the position change says something the last five weeks of price do not | $V$ above 0.8 over the whole period | holds — the price of the last five weeks explains at most half of the position change, in the whole period and in both parts of it |  |
| `price_moves_with_funds` | pressure | the price moved the funds' way in the same week, so there is something to give back | at most 50% | holds — in most pairs the market the funds bought most rose more than the one they sold most |  |
| `funds_keep_adding` | failure:news | if the change carried news, funds would still be adding after our exit | at least 60% | holds | same way 0.49, without grains 0.499, pairs 431 |
| `hurry_in_violent_weeks` | failure:high_vol | the hurry is also over in violent weeks | $C_2$ above 0.25 in violent weeks | undecided — too few pairs in every class | C2 other weeks 0.0455, violent weeks 71, pairs 33 |
| `funds_do_not_undo_in_week_1` | failure:over_early | funds are not already undoing the trade in the first week | $C_1$ below -0.25 | holds | C1 0.253, without grains 0.249, pairs 431 |
| `takers_since_2021` | failure:post_2021 | producers still take most of it from 2021 on | PM share below 0.5 | holds — left out for fewer than 20 pairs: livestock | PM 0.566, SD 0.212, OR 0.224, NR -0.000944, PM without grains 0.397, pairs 147 |
| `enough_pairs_beside_a_heavy_lean` | failure:slow_lean | the part of the trade for which a payment was published happens often enough to be a habit | fewer than 12 a year, four classes together | **refuted** | both a year 5.79, one a year 11.1, none a year 11.1, both a year, old commercials 5.59 |
<!-- eda-checks:end -->

**In the months when SPY and IEF both fell** (12 of 139, 2010-06 to 2021-12; the change of positions between two report days beside the returns between the **same two days**, nothing before the fall):

| | energy | metals | grains | livestock | all | standard error of all |
|---|---|---|---|---|---|---|
| funds' net buying, in usual months, joint falls | -0.07 | -0.73 | +0.20 | +0.08 | **-0.13** | 0.14 |
| the same, other months | +0.00 | +0.07 | +0.00 | -0.02 | +0.01 | |

The reading fixed beforehand is *no clear side* (the line is -0.25). Without 2013 the mean is -0.22 and the word stays. Metals are the exception: funds sold them in 9 of the 12 months (-0.73, standard error 0.31). Producers took a little less of it than in other months (0.66 against 0.74).

*Repaired 2026-12-28.* The first run used calendar months, so up to a week of position changes came before the month's fall ([joint_falls_plan.md](joint_falls_plan.md), last section). It gave 14 months, -0.20 (standard error 0.12) and the same word, but -0.28 without 2013, which would have been *funds left commodities*. Those numbers are withdrawn.

## 3. Standard panels

- **P1 signal and input audit:** every report from 2006-06 is a week from the next; the five trader groups add up to zero in every market and week; oats lack 115 reports. Data suffice in all four classes.
- **P4 events, regimes and change over time:** producers' share is 0.59 before 2018, 0.57 from 2018 and 0.57 from 2021. Weeks with VIX above 25 give 33 pairs, too few in every class, so nothing is known about a violent market.
- **P8 redundancy:** price explains less than half of the position change, so the signal is not last week's price under another name. In most pairs, though, the price moved the funds' way in the same week.

## 4. Failure conditions

- The hurry is undone before we can trade: not seen. In the week after, funds go on in the same direction with a quarter of the first change ($C_1$ 0.25), then stop ($C_2$ 0.02).
- News rather than hurry: funds go on after our exit in 49% of pairs, no better than a coin.
- Violent market (`high_vol`): undecided, too few pairs.
- More money on the other side (`post_2021`): producers still take 0.57, but 0.40 without grains.
- Only beside a heavy slow lean, where a payment was published: **refuted as a habit**. Both legs stand there 5.8 times a year; the line was 12.

## 5. Spec choices

None made. What a later plan must fix beforehand: all four classes, or only grains and livestock, where the other side is the producer.

## 6. Economic case

Who, pressure and trace held. Returns are unread. Two facts make the idea smaller than its card. Funds mostly move a whole class in one direction, so a clear buy and a clear sell in the same class come 28 times a year, where independent markets would give about 63. And the published payment sits mostly beside a heavy slow lean, which happens 5.8 times a year. The thesis predicts a positive return for the market the funds sold less the one they bought.

## 7. Predictive looks

Predictive looks: 0

## 8. Conclusion

Recommendation: narrow
Reason: the links without returns held, but the payer is the producer only in grains and livestock and the part with a published payment is rare; so no look of its own, only one ingredient of the second part (2010 to 2021) of the joint question on IDEA-118.
Concluded: 2026-12-28
Lead decision: pending
