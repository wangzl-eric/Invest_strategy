# EDA — IDEA-095 the best book from recorded results, and the futures table as a risk forecast

*2026-12-15 · all data to 2021-12-31 (lake only, training sandbox DX136) · plan: [eda_plan.md](eda_plan.md) · notebook: [eda.ipynb](eda.ipynb)*

## 1. Economic logic

**Who pays.** Those who cannot hold stocks when credit is tight. In the tenth of months when credit did worst, the five stock
ETFs lost 5.3% on average; in any month they gained 0.6%. That premium is real and the book already collects it.

**What the data corrected.** The card said the book leaves the premium on the table because it holds few stocks. It leaves it
because half of its capital is idle: its limit on borrowing is measured before the trend score sells. More stocks add risk, not
pay per unit of risk.

**The futures table** knows how much prices will move, not which way. For stocks that knowledge lasts one to two weeks and
option prices already hold it.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `limits_at_size` was refuted because the book stays under 9% volatility with all limits on: this problem is there. `power` was refuted because the chance was under 0.10 (history: that line was abolished on 2026-12-21, DX165).*

> Which day: `high_vol`, `low_vol` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** returns_size (returns), known_vix (trace).
> **Failure rows refuted by their own line (read each row for which way it was asked):** fail_qe (qe_expanding), limits_at_size (limits), power (power).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_bad_times` | who | Stocks lose when credit is tight, so their holders bear a risk others pay to shed | the mean month in the tenth of months when LQD loses most against IEF is above -1% | holds — stocks fall with credit: the premium is pay for a real risk | mean_month_pct -5.3, any_month_pct 0.6, months 20, negative 17 |
| `pressure_clusters` | pressure | A loud month is followed by a loud month | rank correlation of ES volatility inside the day with SPY's next month is under 0.3 | holds — volatility comes in clusters; daily closes and VIX show it as well | rank_corr_es 0.48, own_closes 0.42, vix 0.58, months 131 |
| `trace_stocks` | trace | The table improves the volatility forecast of the stock ETFs | the loss is not lower at either 5 or 21 sessions | holds — yes for the next one to two weeks, in every year; no for the next month, the horizon a monthly book uses | 5_sessions {'lower_pct': 7.7, 't': 2.7, 'years': '11/11', 'no_2020': 6.3, 'helps': 'yes'}, 10_sessions {'lower_pct': 7.6, 't': 1.9, 'years': '11/11', 'no_2020': 4.7, 'helps': 'yes'}, 21_sessions {'lower_pct': -0.7, 't': -0.5, 'years': '7/11', 'no_2020': 0.3, 'helps': 'no'} |
| `trace_others` | trace | The same holds for Treasuries, gold and oil | the loss is not lower in any of the three groups | holds — gold and oil yes, also for the next month; Treasuries no, because of March 2020 | treasuries_5 {'lower_pct': 1.0, 't': 0.5, 'years': '8/11', 'no_2020': 1.6, 'helps': 'in part'}, treasuries_21 {'lower_pct': -6.6, 't': -0.8, 'years': '8/11', 'no_2020': 2.7, 'helps': 'no'}, gold_5 {'lower_pct': 2.8, 't': 1.7, 'years': '7/11', 'no_2020': 1.7, 'helps': 'yes'}, gold_21 {'lower_pct': 6.8, 't': 2.0, 'years': '7/11', 'no_2020': 5.8, 'helps': 'yes'}, oil_5 {'lower_pct': 3.6, 't': 1.2, 'years': '8/11', 'no_2020': 5.3, 'helps': 'in part'}, oil_21 {'lower_pct': 9.1, 't': 1.7, 'years': '9/11', 'no_2020': 10.3, 'helps': 'yes'} |
| `returns_size` | returns | More in stocks raises the return for the risk taken and does not deepen the fall | no size beats the recorded book on both Sharpe and Calmar over 2005 to 2021 | **refuted** — [Sharpe, Calmar, deepest fall %] at 10% volatility: 10% in stocks ties, 20% and 40% are worse | recorded [0.6, 0.23, -25.9], 10_pct [0.61, 0.22, -28.1], 20_pct [0.56, 0.2, -28.6], 40_pct [0.49, 0.16, -29.5] |
| `returns_sizing` | returns | Sizing by a forecast lowers the deepest fall at the same volatility, the better forecast more | the fall is not smaller with any forecast | undecided — 2011 to 2021: some rows fall less, none beyond chance, and every one has a lower Sharpe ratio | rows 20, fall_smaller 14, best_by_points 7.8, range_clear_of_zero 0, sharpe_higher 0, sharpe_fixed 0.61, sharpe_sized [0.41, 0.56] |
| `fail_bear` | failure:equity_bear | In a long bear market the larger sleeve loses more than the book can make up | reported, no line: candidate against the recorded book and 60/40, 2007-10-09 to 2009-03-09 | holds — % at 10% volatility: the trend score had most of the stocks sold | candidate 4.7, recorded 17.7, 60/40 -29, SPY -31.4 |
| `fail_rebound` | failure:bear_rebound | The market turns within days and a sleeve cut for volatility misses it | reported, no line: size of the volatility-sized sleeve on bear_rebound days against the fixed one | holds — cut to under half just when the sleeve earned most | days 129, mean_size 0.58, sleeve_return_those_days_pct 18.1, missed_pct 7.3 |
| `fail_qe` | failure:qe_expanding | A central bank ends the selling and the forecast stays too high for weeks | reported, no line: realized over forecast volatility of SPY, next 21 sessions, inside and outside | **refuted** — median of realized over forecast: too high everywhere, no more so inside | inside 0.8, outside 0.75, days_inside 1152 |
| `fail_calm` | failure:low_vol | A shock out of a calm market finds the sleeve at its largest | reported, no line: size the close before SPY's ten worst days with VIX under 20 | holds — 1 = the fixed size; the sized sleeve is largest when the shock comes | mean_size 1.73, smallest 1.06, largest 2.24, mean_day_pct -3.4, dates ['2007-02-27', '2015-08-21', '2015-08-24', '2018-02-05', '2018-10-10', '2018-10-24', '2018-12-04', '2019-08-05', '2020-02-24', '2020-02-25'] |
| `fail_no_hedge` | failure:stock_bond_corr_positive | Stocks and bonds fall together, so the rest of the book does not cushion the sleeve | reported, no line: correlation of the sleeve and the rest, inside and outside the state | holds — the rest as the trend score leaves it, against the stock sleeve | inside 0.24, outside -0.02, days_inside 505 |
| `coverage` | failure:coverage | Point to settle: the inputs cover the years | a root misses more than a quarter of its rows, or a curve has a hole | holds — gold misses a fifth of its rows; those days use closes, nothing is filled in | ES {'missing_pct': 0.5, 'same_22_days_corr': 0.96}, ZN {'missing_pct': 0.2, 'same_22_days_corr': 0.89}, GC {'missing_pct': 21.2, 'same_22_days_corr': 0.9}, CL {'missing_pct': 0.5, 'same_22_days_corr': 0.93} |
| `faster_lag` | trace | Point to settle: what a table row one session fresher would be worth | reported, no line | holds — [as used, one session fresher] % lower loss: four points more; known at 17:00, before the next open | stocks_5 [7.8, 12.2], stocks_10 [7.6, 12.8], stocks_21 [-0.8, 3.5] |
| `known_vix` | trace | Point to settle: the table still adds once VIX is known | SPY: the loss is not lower with the table on top of closes and VIX, at 5 or at 21 sessions | **refuted** — VIX, free and daily, already holds what the table knows about stocks | 5_sessions {'table_adds_pct': 1.4, 't': 0.5, 'vix_adds_pct': 13.3}, 10_sessions {'table_adds_pct': -1.5, 't': -0.5, 'vix_adds_pct': 14.1}, 21_sessions {'table_adds_pct': -9.2, 't': -1.1, 'vix_adds_pct': 8.1} |
| `limits_at_size` | failure:limits | Point to settle: the book reaches 10% volatility inside the limits in force | its volatility with all limits on is under 9% | **refuted** — [volatility %, over cash % a year, Sharpe, deepest fall %, capital used], one limit more per row | no limit [9.8, 6.0, 0.62, -14.9, 1.85], stocks at most 40% of the risk [9.8, 5.7, 0.58, -16.5, 1.93], and 25% per ETF [7.8, 5.1, 0.65, -12.7, 1.3], and 1.5 times the capital [7.1, 4.9, 0.7, -12.7, 1.19], and half at -10%, out at -20% [6.9, 4.4, 0.63, -12.4, 1.15] |
| `power` | failure:power | Point to settle: what 2022 to September 2025 can show | the chance to pass is under 0.10, the line of DX130 | **refuted** — 45 months; the recorded book and its variants have already been read on these years | novel_14_tests 0.012, documented_14_tests 0.047, novel_1_test 0.135, documented_1_test 0.153, beats_6040 0.36 |
<!-- eda-checks:end -->

## 3. Standard panels

**P1 signal and input audit.** One day's volatility inside the day, as a yearly rate, 2010-06 to 2021:

| future | median | highest 1% of days above | largest day | overnight share | rows missing |
|---|---|---|---|---|---|
| ES | 10.1% | 57% | 158% on 2020-03-17 | 36% | 0.5% |
| ZN | 3.8% | 12% | 26% on 2016-06-27 | 33% | 0.2% |
| GC | 11.3% | 41% | 104% on 2020-03-25 | 52% | **21.2%** |
| CL | 24.9% | 125% | 1,064% on 2020-04-22 | 41% | 0.5% |

The tails are long, so every forecast is fitted on logs. Missing rows are not filled: those days are not scored, and the
book uses the closes on them.

**P4 events and regimes.** Nobody sees a fall coming. At SPY's high the three forecasts said 7% to 20% for the next five
sessions and 16% to 40% came. Once the fall has started, the table reacts faster: ten sessions after the high of February
2020 it said 52%, closes 31%, and 79% came. The gain sits in loud markets. With VIX over 25 (319 days) the loss over five
sessions is 23% lower, with VIX under 15 (1,178 days) 5%.

**P8 redundancy.** The forecast with the table correlates 0.79 with the 63-session standard deviation the recorded book uses,
0.92 with the one from closes and **0.88 with VIX**.

### The volatility race: how much the table lowers the loss

QLIKE, each year scored by a fit that has not seen it, 2011 to 2021. "Helps" was fixed in the plan: lower, t of 1.645 or more,
at least 7 of 11 years, and lower without 2020.

| | 5 sessions | 10 sessions | 21 sessions |
|---|---|---|---|
| stocks (ES) | **+7.7%**, t 2.7, 11/11, helps | **+7.6%**, t 1.9, 11/11, helps | −0.7%, t −0.5, 7/11, **no** |
| Treasuries (ZN) | +1.0%, in part | −1.4%, no | −6.6%, no (+2.7% without 2020) |
| gold (GC) | +2.8%, helps | +3.8%, in part | +6.8%, t 2.0, helps |
| oil (CL) | +3.6%, in part | +6.0%, helps | +9.1%, t 1.7, helps |

R² of the stocks in the years left out, closes against closes and table: 0.36 and 0.39 at five sessions, 0.36 and 0.35 at 21.
Against the 63-session standard deviation the loss at 21 sessions is 22.7% lower with the table and 23.3% lower without it:
the gain comes from dropping a slow estimate, not from the futures.

### Baseline: what the idea would be judged against

| 2005-09 to 2021 | Sharpe | over cash a year | volatility | deepest fall | Calmar | at 10% volatility: deepest fall | at a 10% deepest fall: over cash a year |
|---|---|---|---|---|---|---|---|
| **Candidate, in sample** | 0.63 | 4.4% | 6.9% | −12.4% | 0.36 | −17.8% | 3.6% |
| **Candidate, picked again without each year** | 0.58 | 4.0% | 6.9% | −18.5% | 0.22 | −26.0% | 2.2% |
| Recorded book | 0.60 | 1.6% | 2.6% | −7.3% | 0.21 | −25.9% | 2.2% |
| 60/40 | 0.73 | 8.0% | 10.9% | −31.5% | 0.25 | −29.1% | 2.5% |
| SPY | 0.56 | 11.0% | 19.5% | −55.4% | 0.20 | −31.4% | 1.9% |

Candidate less 60/40, Sharpe ratio: −0.10 (95% range −0.59 to +0.36) in sample, −0.15 (−0.53 to +0.20) picked again. Curves,
every table and the three worst stretches are on the [page](2026-12-15_IDEA-095_多放股票急跌止损_数据探索.html); the spec is [candidate.md](candidate.md).

## 4. Failure conditions

| condition (thesis) | proxy | what the data shows |
|---|---|---|
| A long bear market with sharp rallies | `equity_bear` | Partly. From October 2007 to March 2009 the candidate made 4.7% at 10% volatility, the recorded book 17.7%, 60/40 −29.0%: the trend score had sold most of the stocks. |
| The market turns within days | `bear_rebound` | Confirmed. On those 129 days the candidate lost 2.6% a year over cash while 60/40 made 17.9%. A sleeve sized by volatility stood at 0.58 of its usual size. |
| A central bank ends the selling early | `qe_expanding` | Not found. Forecasts run too high everywhere, no more so while the balance sheet grows (realized over forecast 0.80 inside, 0.75 outside). |
| A shock out of a calm market | `low_vol` | Confirmed for sizing by volatility: before SPY's ten worst calm days the sleeve stood at 1.73 times its usual size. |
| Stocks and bonds fall together | `stock_bond_corr_positive` | The weakest state. 505 days at −5.1% a year against +7.9% on the others. Two years of days carry an error near 7 points, so it is a warning, not a finding. |

## 5. Spec choices

Each switch at 10% volatility: the mean over all pairs of the 54 books that differ in that switch alone, 95% range.

| switch | Sharpe ratio | deepest fall, points smaller | kept in how many of 16 rounds without a year | in the candidate |
|---|---|---|---|---|
| 20% in stocks for 10% | −0.07 (−0.19 to +0.04) | −0.5 (−2.3 to +3.5) | 10% in 16 | 10% |
| stock sleeve sized by volatility | −0.03 (−0.17 to +0.12) | 0.0 (−5.9 to +4.5) | fixed in 15 | no |
| whole book sized by volatility | −0.06 (−0.22 to +0.11) | −0.7 (−8.7 to +3.5) | | no |
| trend score on stocks too | +0.04 (−0.19 to +0.26) | +5.6 (−1.8 to +12.5) | **9** | yes, the least certain choice |
| VIX line at 1.10 | +0.08 (+0.01 to +0.15) | +3.5 (−0.3 to +5.4) | on in 16 | yes; found on these same years |

**The table in the book.** Twenty ways to size by a forecast, 2011 to 2021, 20% in stocks: Sharpe 0.41 to 0.56 against 0.61
for fixed sizes. The smallest fall, −19.5% against −27.3%, comes from the futures table alone, weekly, on the whole book. Its
range touches zero, it trades 19.5 times a year instead of 11.1, and without 2020 the fall is deeper than with fixed sizes.
By the rule of the plan the table stays out, and so does sizing by volatility.

**From the recorded book to the candidate,** at real size with every limit on:

| step | Sharpe | over cash a year | volatility | deepest fall | capital used | change in Sharpe |
|---|---|---|---|---|---|---|
| recorded book, limits before the trend score | 0.60 | 1.6% | 2.6% | −7.3% | 49% | |
| 1. limits after the score | 0.61 | 4.2% | 6.9% | −13.6% | 114% | +0.01 (−0.12 to +0.12) |
| 2. VIX line | 0.75 | 5.0% | 6.7% | −9.7% | 115% | +0.13 (+0.02 to +0.30) |
| 3. 10% in stocks = candidate | 0.63 | 4.4% | 6.9% | −12.4% | 115% | **−0.111 (−0.232 to −0.003)** |

The steps were read after the results. Step 2 without step 3 was not in the grid, so it is not a candidate here.

**Limits.** With all of them on the book stops at 6.9% volatility. The 25% cap does most of it and costs no Sharpe ratio,
because what it cuts is borrowed SHY and TIP. A higher target needs a change of limits, which is the owner's decision.

**Deviations from the plan.** CPER did not move for five sessions in 2012, so it has no log volatility: 15 forecasts per horizon
use its own 63-session one. Added after the results: the three steps, the stock sleeve after quiet and loud months, SPY as the
only stock fund, and USO's falls against the same year.

## 6. Prior and power

Written 2026-12-15, before anything from 2022 on was read for this book.

- **Prior:** a true Sharpe ratio of 0.58, the value picked again without each year, with a standard error of 0.25.
- **Power:** 45 months from January 2022 to September 2025. The base book family has 13 counted trials, so this would be the
  14th: **4.7%** to pass as `documented`, **1.2%** as `novel`. Counted from 1 it is 15.3% and 13.5%. The line is 10% (DX130).
- **Against 60/40** it would come out ahead in 36% of cases. Over 45 months two such books differ by 0.47 in Sharpe ratio by
  chance alone.
- **What would raise it:** more years, not a better book. A true 0.58 needs about 23 years. The recorded book's review has
  read to 2025-03-25, so these 45 months are not fresh for the family either. The untouched years are 1970 to 1992, where
  the frozen design of goal G127 stands ready ([PR 301](https://github.com/wangzl-eric/Invest_strategy/pull/301)).
- **In sample, after 54 tries,** the chance that 0.63 is more than luck is 52% (deflated Sharpe ratio).

## 7. Predictive looks

Predictive looks: 0

Everything ran in the training sandbox (DX136): data to 2021-12-31, no look, no trial. The [log](sandbox_log.jsonl) has 207
lines: 92 books, 87 of the volatility race and 28 small reads. None of the failed rules of IDEA-093, IDEA-094 and G136 is in
the candidate; the page says why, with one number each.

## 8. Conclusion

Recommendation: close
Reason: The returns link is refuted: none of the three larger stock sizes beats the recorded book on both Sharpe and Calmar, and the stop the card leans on failed in G136 (56% of pairs against the 65% where it starts to pay). The futures table does improve the volatility forecast of stocks for one to two weeks (7.7% lower loss, 11 of 11 years), but not for the month a monthly book uses, and VIX already holds it. What is worth keeping, limits measured after the trend score, is not about stocks and belongs to the base book.
Concluded: 2026-12-15
Lead decision: close (lead, 2026-12-23). The book already collects the equity premium; more stocks only concentrated its risk (Sharpe 0.61, 0.56, 0.49 at 10, 20, 40%), and the stop cost 2.2 points a year at 10% volatility when every sharp fall was sold, with nobody who could be named as paying for it (reason reworded 2026-12-24: who sells is not in the data; the decision is unchanged). The one run on 2022 to 2025-09 gave Sharpe 0.15, against 0.23 for 60/40 and 0.19 for the recorded book.

Remark, 2026-12-23 (G280): the one holdout run of this book (2022-01 to 2025-09, G138) did not clear its line: Sharpe 0.15 for
the candidate, 0.23 for 60/40, 0.19 for the recorded book. It is not an open candidate.

## 9. Failure review

### Where it failed

At the returns link. The card said a larger stock sleeve earns more per unit of risk without a deeper fall. At 10% volatility
the sizes 10, 20 and 40% give Sharpe ratios of 0.61, 0.56 and 0.49 and Calmar ratios of 0.22, 0.20 and 0.16, against 0.60 and
0.23 for the recorded book. The line was to beat it on both. The second half of the card, the stop on day three, had failed the
day before. The futures branch broke at one month: −0.7% where the line was above zero with t of 1.645.

### Why, in the data

- **Ten percent in stocks is already half of the risk.** After the trend score the sleeve carries 46% of the book's risk at 10%,
  78% at 20% and 93% at 40%. Sleeve and rest are uncorrelated (−0.01), so an even split is close to the best there is and
  anything more gives the diversification away.
- **The pay came from SPY.** From 2011 to 2021 its Sharpe ratio was 0.89; IWM, EFA, EEM and EWJ had 0.19 to 0.59. Before 2011
  EEM led and SPY had 0.13.
- **The idle part was the capital.** The recorded book measures its 1.5 times limit before the trend score cuts the positions,
  so it holds 49% of its capital. The same limit after the cut brings 2.7% a year more at the same Sharpe ratio.
- **Sizing by volatility sells what pays next.** After a month in the loudest third the sleeve's Sharpe ratio was 1.26 from 2011
  to 2021 and 0.20 after a quiet one; from 2005 to 2010 it was 0.04 and −0.44. The rule itself
  works where it is known to: on SPY alone since 1993 it lifts 0.51 to 0.61, close to the 0.50 to 0.59 of Harvey et al. (2018)
  on S&P futures. Since 2011 it adds nothing (0.89 and 0.90). Ours uses the paper's
  half-life of 20 sessions and is sized daily, before costs.
- **The three worst stretches** differ. In 2008 to 2009 (−12.4%, 320 sessions) the stocks were gone and silver, gold and grains
  turned together. In May 2006 (−11.0%, 24 sessions) and January 2018 (−9.4%, nine sessions) a fast fall met the book at full
  size: the rebalance of 31 January 2018 had just raised stocks from 61% to 79%. A monthly book cannot answer such a fall.
- **The difference between in sample and out of year is autumn 2008.** Without 2008 in view the rule leaves stocks outside the
  trend score, and at 10% volatility those three months cost 12.4% instead of 2.3%.

### Scope comparison

Same years, costs and 10% volatility, in sample.

| choice | Sharpe | deepest fall | Calmar | worst month |
|---|---|---|---|---|
| 10% in stocks, five funds, trend score on the rest only | 0.61 | −28.1% | 0.22 | −8.5% |
| 20% | 0.56 | −28.6% | 0.20 | −8.2% |
| 40% | 0.49 | −29.5% | 0.16 | −8.4% |
| none | 0.49 | −28.3% | 0.17 | −6.9% |
| 10%, SPY as the only fund (hindsight) | 0.76 | −28.4% | 0.27 | −8.4% |
| 10%, trend score on stocks too | 0.60 | −22.8% | 0.26 | −6.0% |
| 10%, trend score on stocks, VIX line (the pick) | 0.69 | −15.3% | 0.45 | −6.1% |
| 10%, sized by its own volatility | 0.59 | −30.0% | 0.20 | −9.1% |
| recorded book, 5% | 0.60 | −25.9% | 0.23 | −6.4% |

Only SPY alone changes the answer, and choosing it now is hindsight: before 2011 it was next to last of the five.

### What to add

Ranked. None is tested; the chances are judgement, not computed.

1. **The base book with its limits measured after the trend score, no extra stocks.** It forecasts nothing: the same premia with
   the idle capital in use, 2.6% volatility to about 7%. Against it: the fall grows with it (−13.6% in sample, over the 10% of
   DX107) and it needs 114% of capital on average. The Sharpe ratio stays as it is: about 80%. A pass on 2022 to 2025: under
   10%. Needs the owner's drawdown line, no new data.
2. **The VIX line on that book.** Credit is sold first when funding tightens. It was found on these years and keeps a third of its
   worth without 2020. About 35% that it helps in new years. Needs more credit squeezes than 2022 to 2025 hold.
3. **The futures table as the risk estimate of gold and oil only,** where no VIX is at hand: 6.8% and 9.1% lower loss at a month.
   Commodities are 9.6% of the book, so about 5% that the book shows it. First compare with GVZ and OVX, which are free and not
   in the lake.

Seen on the way, not tested, no card proposed: ES earned 9.7% a year overnight and 4.6% in the day session from 2010 to 2021,
which takes a round trip a day to collect. USO was weak for ten sessions after sharp three-day falls (−1.6%) and about as weak after
sharp rises (−1.2%), so it is oil in turmoil, not falls that go on.

**Opened for this EDA:** [Harvey et al. 2018](https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf)
(Exhibit 8) and [Bollerslev et al. 2018](https://pure.au.dk/ws/files/154593513/Bollerslev_2018_Risk_everywhere_VOR.pdf) (p. 2732);
abstracts of [Andersen et al. 2003](https://www.nber.org/papers/w8160),
[Corsi 2009](https://econpapers.repec.org/RePEc:oup:jfinec:v:7:y:2009:i:2:p:174-196) and
[Cederburg et al. 2020](https://econpapers.repec.org/RePEc:eee:jfinec:v:138:y:2020:i:1:p:95-117). Our race agrees with them at five
to ten sessions and not at 21.
