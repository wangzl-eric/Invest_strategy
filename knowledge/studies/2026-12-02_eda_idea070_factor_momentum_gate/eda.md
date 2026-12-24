# EDA — IDEA-070 basket momentum pauses after a losing month

*2026-12-23 · descriptive data to 2025-09-30; two P7 looks, training period to 2021-12-31 (lake only) · plan:
[eda_plan.md](eda_plan.md), committed 2026-12-02 and amended 2026-12-23, both before any data run · checks:
[checks.py](checks.py) · gate: [spread.py](spread.py) · looks: [run_looks.py](run_looks.py) · descriptive part:
[survey.py](survey.py) · notebook: [eda.ipynb](eda.ipynb) · page: [数据探索](2026-12-23_IDEA-070_动量停一停_数据探索.html)*

**In one paragraph.** Over 77 equity ETFs the 12-1 momentum rank has a mean rank IC of +0.075 (t 3.00, 134 month-ends)
with next month's return after a month in which last year's winners beat the losers, and −0.027 (t −0.86, 116) after a
month in which they lost: a difference of 0.102 (standard error 0.040, t 2.52), training period only. This is the same
fact as the spread's one-month autocorrelation of 0.14 already on the card, not a second piece of evidence. Losing
months are not simply turns of the market. The flow link in the story was not found. Recommendation: one condition
test, on the lead's word.

## 1. Economic logic

The card's story: money that chases last year's winners comes in waves, so a losing month for winners minus losers marks
a turn in leadership, and whoever keeps the full rank through it gives back part of the year's gain. What the data keep:
the rank does work only after a winning month, and losing months lie somewhat more often where the market turned. What
they do not: the winners' trading volume does not fall after a losing month, so the waves of flow are not seen. The
persistence is what Ehsani and Linnainmaa and Gupta and Kelly describe for factor returns.

## 2. Implications: results

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `winners_volume_eases_when_off` | who | Flows into winners ease after a losing spread month (dollar volume ratio lower when off) | not lower when off | undecided — -6.7% when off (t -0.2) | inside 0.405, outside 0.473, diff -0.0673, t -0.16, months_inside 131, months_outside 153 |
| `off_months_follow_market_turns` | pressure | Losing spread months cluster at turns of the market (share higher by 10 points or more) | share not higher when off | holds — a turn in 47% of off months against 35% of on months | inside 0.471, outside 0.35, diff 0.121, t 2.11, months_inside 136, months_outside 160 |
| `gate_is_its_own_state` | trace | The gate is neither the bear state nor a coin flip (phi below 0.3, mean off run 1.5 or more) | phi 0.6 or more | holds — phi +0.08, mean off run 2.2 months | phi 0.0827, mean_off_run 2.19, longest_off_run 9, off_share 0.459, months 296 |
| `p7_y_ic_gate_off` | returns | The 12-1 rank points the wrong way after a losing spread month (P7-1, training only) | mean rank IC at or above the on-state IC | holds — rank IC -0.0268 (t -0.86) when off | ic_mean -0.0268, t -0.863, n 116, nw_lag 1, p_value 0.806, bh_adjusted_p 0.991, n_family_specs 9, research_clock 2021-12-31, ledger_id 106 |
| `p7_y_ic_gate_on` | returns | The 12-1 rank works after a winning spread month (P7-2, above 0.024, training only) | mean rank IC <= 0 | holds — rank IC +0.0751 (t 3.00) when on | ic_mean 0.0751, t 3, n 134, nw_lag 1, p_value 0.00137, bh_adjusted_p 0.0137, n_family_specs 10, research_clock 2021-12-31, ledger_id 107 |
| `gate_flips_more_in_high_vol` | failure:high_vol | In choppy markets the sign flips at random (changes per month higher inside by 0.1 or more) | not more changes inside | undecided — 0.46 changes a month inside, 0.41 outside | inside 0.464, outside 0.41, diff 0.0542, t 0.771, months_inside 56, months_outside 239 |
| `off_in_the_bear_rebound` | failure:equity_bear | After a bear market the rebound keeps the gate off (off share higher inside by 10 points or more) | not higher inside | undecided — off 46% inside, 46% outside | inside 0.462, outside 0.459, diff 0.00228, t 0.0241, months_inside 26, months_outside 270 |
| `gate_flips_more_after_2021` | failure:post_2021 | The state is noisier since publication (changes per month higher by 0.05 or more) | not more after | undecided — 0.42 changes a month after, 0.42 before | inside 0.421, outside 0.42, diff 0.000885, t 0.0123, months_inside 57, months_outside 238 |
<!-- eda-checks:end -->

By the reading fixed in the plan the mechanism is **neither supported nor refuted** (the who row is undecided, the
pressure row holds), and the card is **not** settled without a trial (P7-1 is below P7-2).

## 3. Standard panels

- **P1 signal and input audit:** 77 funds, 1993-02-01 to 2025-09-30, no duplicate session, no missing return or volume
  after a fund's first, 811 zero-volume rows. 296 month-ends from 2001-02; names with a rank 22 → 77 (48 month-ends
  below 40). The autocorrelation of the spread is not computed (amendment item 5); the card's 0.14 is quoted.
- **Gate counts:** training 251 month-ends, 135 on and 116 off (the card's triage said 137 and 114); 2022 to 2025-09,
  45 month-ends, 25 on and 20 off.
- **The market (first chart of the page).** Off share by the market's past year and its month: up-up 43% (153 months),
  up-down 48% (75), down-up 68% (37), down-down 29% (31). After an up year the spread is unrelated to SPY's month (beta
  −0.07, R² 0.8%); after a down year it falls when the market rises (beta −0.35, standard error 0.09, R² 23%), the
  winners being defensive then (beta to SPY 0.82 against 1.02 for the losers; 1.06 against 1.04 after an up year). Over
  all months the market explains 10%. "Off when SPY's month went against its past year" guesses 57% of months, "always
  on" 54%. 94% of off months stay negative after beta times SPY is taken out.
- **The spread itself:** mean +0.21% a month (t 1.0; training +0.23%), standard deviation 3.5%, skew −0.22, 46% of
  months negative. Without 2008-09, 2009-03 to 05, 2020-03 and 2020-11: mean +0.33%, skew −0.09. Worst months 2009-04
  (−10.9%), 2020-11 (−9.7%), 2008-12 (−9.1%). Off share in NBER recessions 54% (28 months), outside 45%.
- **P4 events, regimes and change over time:** 62 off runs, 31 of one month, mean 2.19 (a coin with the same 46% bias:
  1.85), longest 9; 0.42 changes a month (coin 0.50). The 12-month share of off months has no break (CUSUM 0.61 against
  1.36). Off share by state: CPI above 3% 51% against 44%, hiking cycle 42% against 47%, ten-year yield up more than 0.5
  points in 63 sessions 62% (37 months) against 44%, VIX spike 61% (18) against 45%, high volatility 47% against 46%,
  equity bear 46% against 46%, after 2021 47% against 46%. Several were read; the two large ones have few months.
- **P8 redundancy:** phi of the off state with the two-year bear state +0.08, with high volatility +0.01, with a market
  turn +0.12. The five states together explain 5.4% of the gate.
- **Who the winners are:** the same mix of US styles, sectors, industries, countries and themes on and off; no fund is
  in the top third in more than half of either kind of month; 81% of the top third is still there a month later.
- **Volume** (row `winners_volume_eases_when_off`): the row as written is unreadable, one SPY holding more dollar volume
  than a whole third (median ratio of top to bottom 4.6 when SPY is in the top third, 0.18 when in the bottom). Added
  after seeing that, description only: each fund's dollar volume against its own 12 months, median of the third: top
  +21% off and +21% on, bottom +5% off and −1% on; the gap between the thirds is 5 points lower when off (t −2.1),
  coming from the losers.

## 4. Failure conditions

| condition | proxy | found | note |
|---|---|---|---|
| the sign flips at random in choppy markets | `high_vol` | undecided | 0.46 changes a month inside, 0.41 outside: below the 0.10 line |
| the bear rebound keeps the gate off | `equity_bear` | undecided | off 46% inside and 46% outside |
| factor timing has made the state noisier | `post_2021` | undecided | 0.42 changes a month after and before |

The first chart shows a narrower form of the second: after a year in which the market fell, the spread loses when the
market rebounds. The regime proxy `equity_bear` (20% below the 252-session high) does not pick those months out.

## 5. Spec choices

If the lead wants the test: the card as written. Base Y the 12-1 momentum rank on the 77 funds, horizon 21 sessions,
month-ends; gate 1 when the spread of the past 21 sessions is positive; conditional mode, primary metric delta IC. No
other lookback, cut or threshold was read, so none is offered.

## 6. Economic case

Held: **pressure** (a market turn in 47% of off months against 35% of on months, t 2.1), **trace** (not the bear state,
runs slightly longer than a coin's) and **returns** (both looks in the predicted direction). Not found: **who** (flows
easing). An informed sceptic would say the two looks restate factor momentum already known to exist and already seen
here as 0.14, with no flow evidence behind it, on a base ranking that did not pass alone (IDEA-064). That is fair. What
speaks for it: the direction was fixed before, the source is published, and the difference (0.102) is as large as the
bear-state gate's in the same family (0.096, IDEA-066). Sign the thesis predicted: higher rank IC after a winning month. Read: that sign.

## 7. Predictive looks

Predictive looks: 2

| look | month-ends | rank IC | t | p (one-sided) | p after BH in `xs_momentum` | ledger row |
|---|--:|--:|--:|--:|--:|--:|
| P7-1 (off) | 116 | −0.0268 | −0.86 | 0.81 | 0.99 | 106 |
| P7-2 (on) | 134 | +0.0751 | 3.00 | 0.0014 | 0.014 | 107 |

Training month-ends to 2021-11, horizon 21 sessions, Newey-West lag 1 row. The difference, from one regression of the
two recorded monthly series on an off indicator: on minus off 0.102, standard error 0.040, t 2.52
([p7_difference.json](p7_difference.json)). No third look and no other read of a later return. No curve.

## 8. Conclusion

Recommendation: spec
Reason: the rank works after a winning month and not after a losing one, as the card said, and the gate is not the market or the bear state in another form; but the flow link was not found and the difference restates a known autocorrelation, so one condition test decides
Concluded: 2026-12-23
Lead decision: close (lead, 2026-12-23). The recorded screen (ledger row 108) is a PASS by the rules and stays recorded, but the gate adds nothing to plain momentum. After costs both long-short books earn the same per unit of risk (Sharpe about 0.20), and the version we could hold, the 25 strongest funds, earns about 2 points a year less than SPY at the same beta in the screen book (beta 0.63) and about 4 points less in the whole-share replay (beta 0.52). The gap the exploration saw came from reading the gate at month-end; in mid-month it reverses. Lesson: read a monthly state on other days of the month before building a card on it.

**The owner, 2026-12-23, after that close (DX186):** the card counts as passed, because passed means it may go into the
strategy pool. It is a candidate for the pool. Its fit with the base book was worked out the same day (goal G281,
[combination study](../2026-12-23_combination_and_optimizers/README.md)): a tenth of the risk in the long-only version moves
the book's Sharpe from 0.591 to 0.594 with its paper series and to 0.574 with its whole-share replay, so it does not
clearly help. Nothing of the screen is run again, and the numbers above do not change.

**Read after the run, 2026-12-23** ([回测页](2026-12-23_IDEA-070_动量停一停_回测.html), figure 3). Rank IC with the gate on minus off, by the day the gate
is read, 2001-02 to 2025-09: last session of the month +0.094, last five sessions +0.077 (+0.061 on, −0.016 off), 13 to 18
sessions before month-end −0.048 (+0.032 on, +0.080 off), every session +0.016 (t 0.6); the same shape in 2001–2012 and
2013–2025. The books are the recorded ones: under the engine's no-trade band about 23% of gross stays invested while the
gate is off. In the top-25 long-only book these leftovers earned about 2 points a year before costs; the whole-share replay
sells them and has neither, and the rest of its gap is the trading cost of a small account. Above cash the replay's Sharpe is
0.05 (long-short, maximum drawdown −19.6%) and 0.04 (top 25, −56.8%), against 0.20 and 0.23 in the screen's books.

*Note, 2026-12-23: the decision before the run, spec.* One counted screen of the ranking itself, not the condition test recommended above:
hold the top third by 12-1 momentum only while last year's winners have beaten the losers over the past 21 sessions, T-bills
otherwise. A condition test counts a paused month as zero and subtracts the plain ranking on the same dates, so the good months
cancel and only the losing months' −0.027 is left, about 0.012 a month on average. It answers whether a pause helps a ranking that
did not pass alone; the open question is whether what remains is worth holding.

- **For a run.** Published persistence at the one-month lookback; the difference has the predicted sign in each part of the training
  period (0.03 in 2001–07, 0.12 in 2008–12, 0.14 in 2013–21); long only, ETFs, every input free and in the lake.
- **Against.** No trace of the flows behind it; the same fact as the autocorrelation of 0.14; the spread itself earns 0.21% a month
  (t 1.0); money is idle in nearly half of the months.
- **Fixed before the run.** The 77 funds, the thirds, the 21-session spread and the zero line as on the card. The gate is read every
  five sessions: a state made of one month of returns is stale a month later, and the screen asks that a score read one rebalance
  late keeps half its information. n_trials 12: ten rows of the family, the autocorrelation seen on 2026-12-02 (the lead's ruling on
  the card), this run. Shown beside plain 12-1 momentum, the 77 funds equally weighted, SPY and 60/40 at equal volatility.
- **Not read by either look.** 2022-01 to 2025-09, 45 month-ends, 25 of them on. It is not untouched: the page draws the spread
  month by month to 2025-09 and counts its changes of sign there, so that window is weak evidence, not a holdout.
- **Recomputed** from the raw fund files with separate code: on +0.076 (134 month-ends), off −0.026 (116), difference 0.102 (t 2.5),
  the three parts, 46% of 296 months off, mean spread 0.21% a month. Not recomputed: volume, states, betas, the event table.

The card's role changes from conditioner to alpha when the spec is written (goal G274).
