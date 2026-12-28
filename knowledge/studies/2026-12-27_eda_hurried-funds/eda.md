# EDA — IDEA-117 do hurried funds pay commodity hedgers

Only the plan is written; no data has been read. This page is replaced when there are results. Plan: [eda_plan.md](eda_plan.md)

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

## 7. Predictive looks

Predictive looks: 0
