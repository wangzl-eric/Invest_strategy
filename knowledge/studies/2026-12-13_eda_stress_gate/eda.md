# EDA — IDEA-089 VIX-inversion gate on the credit and inflation-linked sleeves

*2026-12-13 · researcher etf-pairs-rv, goal G118, theme stress-gate · descriptive data to 2025-09-30, P7 looks to
2021-12-31 (three, run once each) · plan: [eda_plan.md](eda_plan.md), committed before any data (a2e5ed21) ·
interactive page: [report/2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html](report/2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html) (download it to open) · notebook: [eda.ipynb](eda.ipynb),
which rebuilds the saved numbers and checks them against the files · code: [checks.py](checks.py),
[figures.py](figures.py)*

## Summary

### Conclusion

**I recommended closing this card, and the lead closed it on 2026-12-13, without a trial** (section 8,
[close memo](../../../alpha_research/research/themes/stress-gate/close_memo.md)). The owner's observation about March 2020 is right: the VIX curve inverted on
24 February, two weeks before the base book began to fall, and selling LQD, HYG, EMB and TIP on that alarm gained 5.0%.
It does not repeat. The other 33 alarms from 2008 to 2021 lost 0.32% each on average, 10.5% in all, and 24 of the 33
lost money. While the rule was out, these four funds earned as much as on other days.

How sure: the average of the 33 alarms is two standard errors below zero. A rule that truly broke even would look this
bad about 3 times in 100.

Added the same evening, after the close: [section 9](#9-failure-review-added-on-2026-12-13-after-the-close) compares what
the gate protects, goes through every exit and says what could be tried instead. It changes no number and no verdict.

### When each number was made

| what | kind | made on | data to |
|---|---|---|---|
| Alarms, descriptive checks and panels: [eda_results.json](eda_results.json), [panels.json](data/panels.json) | new analysis | 2026-12-13 | 2025-09-30 |
| Three counted looks: [p7_looks.json](p7_looks.json), signal ledger rows 52 to 54, and the round trips shown with them | new analysis, each look run once | 2026-12-13 | 2021-12-31 |
| Base book `rp_trend_book_v1`, run `d8cba4eb` | re-read of a recorded run's saved weights and returns, no new backtest | run of 2026-11-04 | 2025-03-25 |
| 60/40 and SPY | computed from adjusted closes in the lake | 2026-12-13 | 2025-03-25 |
| The gated book's own return curve | not run here; goal G120 drew it as an exploration ([PR 282](https://github.com/wangzl-eric/Invest_strategy/pull/282)), read after this conclusion was committed (ace2cc2a) | 2026-12-12 | 2025-09-30 |

**Assumptions.** Payoffs are returns over cash (3-month Treasury bill), the four funds in equal weight, before cost
unless marked net. The alarm reads closes up to the evening before, and the position changes at that day's close. One
way costs 2 bp per fund, also shown at three times that. The base book is net of IBKR Tiered commission and 5 bp of
slippage, monthly, at the next open.

### What the rule is

With $V$ the VIX and $V3$ the three-month VIX, $t$ a trading day and $r_s$ the mean return over cash of LQD, HYG, EMB
and TIP on day $s$:

- **Out** at the close of $t$ when $V > V3$ at the closes of $t-1$ and $t-2$.
- **Back in** at the close of $u$, the first day after five closes in a row with $V < V3$.
- **Gain from stepping out:** $1 - \prod_{s=t+1}^{u} (1 + r_s)$.

*Intuition:* the VIX is the price of insuring the S&P 500 for a month. Near-term insurance is normally cheaper than
three-month insurance (the median ratio is 0.89). When it costs more, people want cover now. The card's claim was that
option traders react within hours while bond funds that owe their investors cash need days to sell, so the curve would
warn first. Two closes in a row skip the one-day spikes, which are half of all inversions.

**What it was meant to protect.** The base book holds 18 ETFs in five groups with equal risk each, calmer funds
heavier inside a group, each scaled by its own price trend $g$ from 0 to 1, traded once a month:
$w_i = g_i \cdot L \cdot b_{G} \cdot \frac{1/\sigma_i}{\sum_{j \in G} 1/\sigma_j}$, with $\sigma$ the 63-day volatility,
$b_G$ the group weight that equalises risk and $L$ the leverage (at most 150% gross). The trend gate works in long
declines. It is too slow for a run that starts and ends between two month-ends.

### Key evidence

| question | number | compare with | what it means |
|---|---|---|---|
| What do the four funds return in the 10 sessions after an alarm? | **−0.04%** (standard error 0.34%) | +0.22% on other days | Lower, but well inside the noise. The whole gap comes from September 2008; without it the two are equal. |
| What do they return while the gate is out? | **2.35 bp** a day | 2.11 bp while it is in | Sitting in cash gives up their ordinary return. |
| What does one round trip earn? | **−0.32%** (standard error 0.16%) | above zero needed | 24 of 33 lose, and 15 are whipsaws (bought back higher within 10 sessions). With March 2020 counted the average is still −0.16%. |
| How often does it trade, and at what cost? | **2.3** round trips a year, 4 bp each | at most 6 a year in the plan | At the measured 2 bp a side, cost is not the main loss: the average alarm loses eight times as much. |
| Would a recorded test see a real effect? | passes **11%** of the time | 20% in the plan | The sample holds 22 crisis months. One chance in five needs 44. |

![Gain from stepping out at each of the 34 alarms](figures/payoff.png)

*One bar per alarm, return over cash of the four funds that was avoided, before cost. Grey: March 2020, the episode that
gave the idea, not counted in the averages.*

### The best case for the gate

On the base book the gate looks cheaper than on the funds themselves, because the book held few of them at most alarms.
Over 14 years the other 33 alarms cost it 0.2% of NAV before trading cost, and March 2020 paid 1.8%. As insurance that
is not expensive.

That depends on the trading cost. At 2 bp a side the 33 alarms cost 0.4%. The recorded book is charged more: 5 bp a side
plus commission, and the same again on the cash fund it buys instead. Goal G120 ran this rule inside the book at those
costs ([PR 282](https://github.com/wangzl-eric/Invest_strategy/pull/282), an exploration, not a recorded test). There
March 2020 paid 1.7 points and the other 40 alarms to September 2025 took 1.9, most of it trading cost. The insurance did
not pay for itself.

The low figure also rests on September 2008, which earned the book 1.0% of NAV. Without that alarm the remaining 32 cost
it 1.2% before trading cost.

### What we learned

1. **The curve is early, and it is not specific.** It came first or tied with VIX 30 in 10 of 19 cases, and before
   realised volatility in all 5. But in 22 of 41 alarms the VIX never reached 30, and only three of the 34 to the end of
   2021 were followed by a fall of more than 5% in the four funds.
2. **Getting back in is the hard part.** In September 2008 the funds were down 19.8% at worst and 1.7% at re-entry. In
   March 2020 it was 17.1% and 5.0%. At the median alarm they fell only another 0.3% before they rose.
3. **March 2020 hurt because of the weight.** The book held 46% of NAV in the four funds at that alarm, the most of any.
   In August 2019 it held 42% and nothing happened.
4. **Do not retry this with another filter or threshold.** The trouble is what the funds do after an alarm, not how the
   alarm is counted.

### Other patterns seen (observed, not tested)

- **Gold rose after alarms:** +1.43% in five sessions against +0.11% on other days. That is 2.2 standard errors, and the
  largest of the 18 comparisons on this page, so chance alone could produce it.
- **TIP and LQD were weak at 21 sessions:** 1.8 and 1.5 standard errors below their ordinary return. By then the gate is
  usually back in.
- **No alarm in the bank run of March 2023:** the ratio peaked at 0.995 on 13 March with the VIX at 26.5.
- **Seven of the 41 alarms sit on a date everyone knew about:** the Brexit vote, the Greek referendum, a French and
  three US elections, and the US debt ceiling of 2013. There the curve prices a date, not a run.
- **The month-end decides how much a run costs the base book.** In 2008 its trend gate took the four funds to zero on
  1 October, before the worst weeks. In 2020 the fall ran from 9 to 18 March, between two rebalances.

### What happens next

1. **The card is closed,** with no trial and no second try at another threshold (section 8).
2. **Two directions are left for later, not tested, with no card open:** a limit on the combined weight of these four
   funds, at a level fixed in advance; and one hedge (VIX futures or VIXY) instead of selling and buying back four funds.
   The [close memo](../../../alpha_research/research/themes/stress-gate/close_memo.md) says what each could and could not do.
3. **What would reopen the idea:** a signal of the selling itself, such as fund outflows (the data goal G91 waits for) or
   the funds' discounts to net asset value. The lake holds neither.

## 1. Economic logic

The card's chain was: bond funds that owe their investors daily cash sell in a run (who), prices fall and volatility
jumps (pressure), the option market sees it first (trace), and the four funds lose over the next weeks (returns).

- **Who: weak.** Volume in the four funds runs at 1.30 times normal after an alarm, against 1.13 on other days. The plan
  expected 1.5. Every sale has a buyer, so volume says little about force.
- **Pressure: refuted.** Volatility of the four funds over the next 10 sessions is 0.91 times that of the past quarter at
  the median alarm, against 0.85 on other days. The plan expected 1.5.
- **Trace: half right.** The curve is early and it trades rarely. It is not a sign of forced bond selling.
- **Returns: not there.** One look refuted, two undecided.

**The thesis, corrected.** An inverted curve says that stock investors want cover now. A run on bond funds needs a second
thing, investors asking those funds for cash, and the curve cannot show it. The two came together in September 2008 and
March 2020. At the other alarms the gate only gives up the premium these funds pay.

**The short variant (b).** Shorting the four funds while the gate is out earns the same payoff a second time, so it would
lose about another 0.32% an alarm, before the borrow fee and the funds' yield. It also faces the rebound with a loss: LQD
rose 4.3% on 13 March 2020, in the middle of the run. I see no case for a separate card.

## 2. Implications: results

*How to read the line on failure conditions below (note, 2026-12-23): "refuted" means the row's own line was crossed, and
some rows were asked the other way round. `power_measured` was refuted because the power was under 0.20 (history: that line was abolished on 2026-12-21, DX165); it says nothing about the market.*

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** pressure_vol_rises (pressure), p7_in_minus_out (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** power_measured (power_measured).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_abnormal_volume` | who | Holders trade for cash when the gate turns on | median ratio < 1.2 | undecided — a volume jump has a buyer for every seller: weak evidence of forced selling | median_ratio 1.3, quartiles 1.13 to 1.58, median_all_other_days 1.13, episodes 38 |
| `who_weight_at_stake` | who | The base book still holds these sleeves when the gate turns on | median weight < 10% of NAV | holds — effective weights of the recorded run, after its own trend gate; the run ends 2025-03-25 | median_weight 0.193, quartiles 0.032 to 0.281, median_all_days 0.227, share_under_5pct 0.28, episodes 40 |
| `pressure_vol_rises` | pressure | Volatility of the four ETFs rises after the gate turns on | median ratio < 1.2 | **refuted** — volatility only, training period; no mean return is read here | median_ratio 0.91, quartiles 0.66 to 1.34, median_all_other_days 0.85, episodes 31 |
| `trace_signal_order` | trace | The inversion is the earliest of the signals a daily book could use | gate-on no later than VIX 30 in under half of the episodes that reached VIX 30 | undecided — looked for from the first inverted close to the re-entry row | share_first_or_tied_vs_vix30 0.53, episodes_with_vix30 19, share_first_or_tied_vs_realised_vol 1, episodes_with_realised_vol_stress 5, trend_gate_level_at_on_median 0.33, episodes_trend_gate_already_zero 8, episodes 41 |
| `trace_round_trips` | trace | The gate trades only in stress | > 6 round trips a year, or out > 25% of sessions | holds | round_trips 41, years 17.8, a_year 2.31, share_of_sessions_out 0.137, sessions_out_median 10, sessions_out_max 77, out_again_within_10_sessions 8 |
| `p7_after_gate_on` (P7) | returns | The four sleeves lose against cash in the 10 sessions after the gate turns on (P7-1) | slope <= 0 | undecided — positive = the gate helps; other days' 10-session excess return minus that after a gate-on row; training period to 2021-12-31 | slope_bp 25.7, t 0.79, p_hac 0.214, p_placebo 0.138, p_episodes 0.229, episodes 33, rows 3465, slope_bp_with_2020_03 44.8, t_with_2020_03 1.23, slope_bp_without_2008_too -0.3, ledger_id 52 |
| `p7_in_minus_out` (P7) | returns | The sleeves earn less on the days the gate is out than on the days it is in (P7-2) | slope <= 0 | **refuted** — positive = the gate helps; daily excess return while in minus while out; training period to 2021-12-31 | slope_bp -0.2, t -0.07, p_hac 0.528, p_placebo 0.549, p_episodes 0.971, episodes 33, rows 3483, slope_bp_with_2020_03 0.7, t_with_2020_03 0.18, slope_bp_without_2008_too -0.8, ledger_id 53 |
| `p7_book_contribution` (P7) | returns | Something is left for the gate to add to the recorded base book, whose trend gate already cuts these sleeves (P7-3) | slope <= 0 | undecided — positive = the gate helps; daily NAV contribution of the book's own four weights, in minus out; training period to 2021-12-31 | slope_bp 0.4, t 0.9, p_hac 0.183, p_placebo 0.124, p_episodes 0.555, episodes 33, rows 3483, slope_bp_with_2020_03 0.7, t_with_2020_03 0.82, slope_bp_without_2008_too 0.2, ledger_id 54 |
| `fail_rates_rising` | failure:rates_rising | A slow rate shock does not invert the VIX curve, so the gate stays in | - (reported) | holds — signal only | 2013_may_sep_gate_on 0, 2013_may_sep_out 0 of 106 sessions, 2022_gate_on 3, 2022_out 26 of 251 sessions, rates_rising_sessions_out_share 0.07, all_sessions_out_share 0.137 |
| `fail_v_shaped_scare` | failure:V-shaped scare | Many alarms are short scares that end before anyone is forced to sell | - (reported) | holds — known only afterwards, so it cannot be used at the gate-on row | episodes_vix_never_30 22, share 0.54, episodes_vix_40_or_more 9, episodes 41 |
| `fail_no_warning` | failure:vol_spike | In a jump the loss is already taken when the second inverted close prints | - (reported) | undecided — returns from the 21-session high to the close of the gate-on row, all before the trade | share_vix_peak_already_seen 0.44, composite_before_median -0.0081, composite_before_worst -0.0531, spy_before_median -0.0497, share_of_gate_on_rows_in_vol_spike 0.54, episodes 41 |
| `fail_policy_backstop` | failure:qe_expanding | A backstop ends the run while the gate is still out | - (reported) | undecided — signal only; the price missed is in the round trips of P7-2 | sessions_vix_peak_to_reentry_median 7, quartiles 6 to 13, out_sessions_in_qe 0.44, all_sessions_in_qe 0.37 |
| `coverage` | failure:coverage | The inputs cover the window and row t shows the close of t-1 | - (reported) | holds — FRED carries a VIX value, and no VIX3M, on some exchange holidays since 2022; the next session shows it | window 2007-12-20 to 2025-09-30, sessions 4472, sessions_to_2021 3533, first_price LQD 2002-07-30, HYG 2007-04-11, EMB 2007-12-19, TIP 2003-12-05, last_price 2025-09-30, dtb3 2002-01-03 to 2025-09-30, vix_missing 0, vix3m_missing 0, ties 1, inverted_closes 464, row_t_shows_the_last_close_before_t True, rows_showing_a_holiday_vix 26, rows_showing_a_holiday_vix3m 0, gate_sessions_that_move_without_holiday_values 0, datasets yfinance/bars/etf_us/1d WARN; fred/macro/global/native WARN |
| `filter_counts` | failure:filter_counts | The count of trades against the fixed filter (the rule does not change) | - (reported) | holds — counts only | in1_out3 81 trips, 15.3% out, in1_out5 69 trips, 18.7% out, in1_out10 55 trips, 25.5% out, in2_out3 46 trips, 11.1% out, in2_out5 41 trips, 13.7% out, in2_out10 34 trips, 19.0% out, in3_out3 29 trips, 8.9% out, in3_out5 27 trips, 10.7% out, in3_out10 24 trips, 14.6% out |
| `cost_per_round_trip` | failure:cost_per_round_trip | What a round trip costs | - (reported) | holds — per unit of the four sleeves; two one-way trades | one_way_bp LQD 2, HYG 2, EMB 2, TIP 2, cost_table etf_screen_costs_20261207.csv, round_trip_bp_1x 4, round_trip_bp_3x 12, range_multiple_on_trade_days_median 1.3, round_trip_bp_range_scaled_median 5.4, round_trip_bp_range_scaled_max 14, round_trip_bp_range_scaled_2020_03 9.4, yearly_bp_of_the_sleeves_3x 27.7 |
| `power_measured` | failure:power_measured | Pass probability at the unit of analysis (crisis months) | under 0.20 | **refuted** — fixed formula of plan §6; months inside one episode are not independent, so this is an upper reading | crisis_months 22, episodes_of_months 15, months_with_the_gate_out 13, pass_at_prior_k4 0.108, pass_averaged_k4 0.137, pass_at_prior_k5 0.092, pass_averaged_k5 0.12, prior_d 0.2 |
<!-- eda-checks:end -->

Two checks were corrected before any look ran, without changing the plan's rule: the look-back window for the first
inverted close, and the handling of exchange holidays on which FRED carries a VIX value.

## 3. Standard panels

**P1 signal and input audit.** VIX, VIX3M and all four funds are complete from 2007-12-20 to 2025-09-30, 4,472 sessions,
with one tie and 464 inverted closes. Both datasets are signed off at WARN. Friday's close becomes available on
Saturday; this EDA carries it to Monday. The gate was out on 13.7% of sessions:

| year | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| out, % of sessions | 56 | 20 | 15 | 25 | 0 | 4 | 11 | 11 | 9 | 2 | 32 | 11 | 22 | 0 | 10 | 0 | 5 | 17 |
| alarms | 5 | 2 | 3 | 4 | 0 | 1 | 3 | 4 | 3 | 1 | 4 | 2 | 2 | 0 | 3 | 0 | 2 | 2 |

**P3 tails.** The four funds correlate 0.39 on average, and 0.49 on days when both are in their worst 5%. One alarm
therefore holds about 1.6 separate bets, not four.

**P4 events, regimes and change over time.** 41 alarms: 25 short scares, 9 tied to a run or a crisis, 7 on a scheduled
date (my attribution, written before any payoff was computed). Every alarm is listed on the
[page](report/2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html) and in [panels.json](data/panels.json). The three that were followed by a fall over 5% to the
end of 2021:

| out | back in | event | sessions | lowest point | gain from stepping out | on the base book |
|---|---|---|---|---|---|---|
| 2008-09-15 | 2009-01-05 | Lehman | 77 | −19.8% | +1.72% | +1.0% of NAV |
| 2009-02-03 | 2009-04-07 | bank nationalisation fears | 44 | −8.2% | +0.09% | +0.4% of NAV |
| 2020-02-26 | 2020-05-01 | COVID, dash for cash | 46 | −17.1% | +5.02% | +1.8% of NAV |

*September 2008 depends on one night.* Traded at that day's open the same alarm gains 4.4%, at the next day's open 0.2%.

**P8 redundancy.** The out state overlaps with every stress signal we have, and adds sessions the others do not flag:

| state | correlation with the out state | out sessions it also flags | its sessions that are also out |
|---|---|---|---|
| VIX/VIX3M above 1.10, the recorded gate of IDEA-047 | 0.39 | 18% | 96% |
| realised-volatility stress, the recorded comparator | 0.47 | 26% | 97% |
| VIX above 30 | 0.49 | 46% | 64% |
| `vol_spike` | 0.46 | 38% | 68% |
| the base book's trend gate on the four funds | −0.25 | | |

Together they explain 38% of it.

### Baseline: what the idea would be judged against

The idea's own curve comes with a recorded test; none was run. Goal G120's exploration shows the book with this gate
switched on and off ([PR 282](https://github.com/wangzl-eric/Invest_strategy/pull/282)). Below is the recorded base book
beside the 60/40 (60% SPY, 40% IEF, reset monthly, 5 bp on what it trades) and SPY (buy and hold, no cost).

![Base book, 60/40 and SPY at 10% volatility: growth of 1 and fall from the peak](figures/vol10.png)

*Growth of 1 on a log scale above, the fall from the last peak below. Each line is cash plus a fixed multiple of its
return over cash. The dashed line marks the end of the training years.*

| 2005-09 to 2025-03 | Sharpe | to 2021 / from 2022 | max drawdown as recorded | at 10% volatility: multiple, over cash a year, max drawdown, Calmar | at 10% max drawdown: multiple, over cash a year |
|---|---|---|---|---|---|
| Base book | 0.52 | 0.64 / −0.12 | −7.0% | ×4.03, 5.2%, −25.9%, 0.25 | ×1.44, 1.9% |
| 60/40 | 0.60 | 0.73 / 0.00 | −32.6% | ×0.93, 6.0%, −30.5%, 0.24 | ×0.30, 1.9% |
| SPY | 0.53 | 0.57 / 0.28 | −55.2% | ×0.52, 5.2%, −31.7%, 0.21 | ×0.17, 1.7% |

The multiples are set after the fact to compare the three; they are not a sizing rule. At ×4.03 the base book would be
192% gross on average and 428% at its peak, more than the 200% a standard margin account allows in ETFs.

**Its worst stretches, and whether an alarm was on** (post hoc, a re-read of saved weights and prices):

| fall | size | from the four funds | alarm on |
|---|---|---|---|
| 2020-03-06 to 03-18 | −7.0% | −6.3% | 8 of 8 sessions |
| 2006-05-10 to 06-14 | −2.7% | 0.0% | no VIX3M yet |
| 2013-05-02 to 2016-03-15 | −2.6% | −1.6% | 74 of 722 |
| 2018-01-26 to 02-08 | −2.5% | −0.4% | 3 of 9 |
| 2008-07-03 to 2009-05-04 | −2.4% | −1.9% | 136 of 209 |
| 2010-11-04 to 11-16 | −2.1% | −1.5% | 0 of 8 |
| 2024-09-27 to 11-15 | −2.0% | −0.9% | 5 of 35 |
| 2019-09-04 to 09-13 | −2.0% | −0.9% | 0 of 7 |

November 2010 and September 2019 were rises in interest rates, and the curve did not invert in either. In March 2020 the
four funds were 46.0% of NAV at the alarm, 39.7% after the rebalance of 2 March and 6.5% after that of 1 April, when
the fall was over.

## 4. Failure conditions

| condition (thesis) | proxy | what the data shows |
|---|---|---|
| A slow rate or inflation shock does not invert the curve | `rates_rising` | Confirmed. No alarm from May to September 2013 and three short ones in 2022. The gate was out on 7% of `rates_rising` sessions against 13.7% overall. |
| A V-shaped scare: the gate sells and buys back higher | not measurable at the time | Confirmed, and the main reason to close. 22 of 41 alarms never saw the VIX at 30, and 24 of the 33 counted round trips lost money. |
| A jump: the loss comes before the second inverted close | `vol_spike` | Partly. At the median alarm SPY was already 5.0% below its highest close of the past month, the four funds 0.8%. The VIX had already peaked in 44% of alarms. |
| A policy backstop ends the run while the gate is out | `qe_expanding` | Partly. Re-entry comes 7 sessions after the VIX peak at the median. In both large runs most of the fall had been recovered by then. |

## 5. Spec choices

None proposed, because the recommendation is to close. Three facts for anyone who builds a daily gate later:

- **The condition harness cannot test one today.** `signals condition` applies a gate only on the book's rebalance rows.
  The recorded VIX gate of IDEA-047 fired on 121 sessions and changed 5 of 209 month-end weights.
- **`vix_term_ratio` loses Friday's close.** The value is dated Saturday and drops out when the series is put on the
  trading calendar before it is carried forward. For this rule that would move 90 sessions, add 15 false
  alarms and miss or delay 11. This EDA does not use it. The fix is goal G123.
- **The count of trades depends on the filter.** One to three inverted closes to leave and three to ten calm closes to
  return give 24 to 81 round trips. I read counts only, no return, and kept the rule as planned.

## 6. Prior and power

- **Prior, written before any look:** a crisis-month effect of 0.20 of its own month-to-month noise (range 0.05 to 0.35),
  raised above the two recorded stress gates (0.11 and 0.09) because this one acts daily.
- **Power:** 22 crisis months (the worst tenth of the 60/40's months since 2007-12), 13 of them with the gate out. The
  pass probability is **0.108** with four counted trials and 0.092 with five; averaged over the prior, 0.137 and 0.120.
- **The line.** The plan's line was 0.20. On 2026-12-13 at 01:30 SGT the owner set 0.10 for priors written after that
  (DX130); this one was written before. On the new line the card would sit at the edge. It changes nothing here, because
  the payoffs close the card, not the power.
- **What would raise it:** 44 crisis months instead of 22, about 37 years of data; assets that fall less together than
  these four; or a gate metric that reads the drawdown itself, which is the owner's decision.

## 7. Predictive looks

Predictive looks: 3

All three read the training period only, to 2021-12-31 (DX52), in family `defensive_vol`, and ran once each on
2026-12-13. The recorded number leaves out March 2020. Positive means the gate helps.

| look | ledger row | slope | t | p, daily data | p, shifted dates | p, one number per alarm | BH p | with March 2020 | also without 2008 | reading |
|---|---|---|---|---|---|---|---|---|---|---|
| P7-1: return in the 10 sessions after an alarm, against all other days | 52 | +25.7 bp | 0.79 | 0.21 | 0.14 | 0.23 | 0.27 | +44.8 bp (t 1.23) | −0.3 bp | undecided |
| P7-2: daily return while in, less while out | 53 | −0.25 bp | −0.07 | 0.53 | 0.55 | 0.97 | 0.63 | +0.7 bp (t 0.18) | −0.8 bp | **refuted** |
| P7-3: the base book's own contribution from the four funds, while in, less while out | 54 | +0.42 bp of NAV | 0.90 | 0.18 | 0.12 | 0.55 | 0.30 | +0.7 bp (t 0.82) | +0.2 bp | undecided |

*Why three p-values:* an alarm is rare, and one method alone can mislead. The first is the usual t-test on daily data.
The second slides the alarm dates along the calendar and asks how often a random placement does as well. The third takes
one number per alarm. The reading uses the weakest; "holds" needed all three at 0.10 or less.

**Shown with P7-1, no claim attached:** mean return over cash after the 33 alarms, with its standard error, and the mean
of other days.

| | 5 sessions | other days | 10 sessions | other days | 21 sessions | other days |
|---|---|---|---|---|---|---|
| LQD | −0.08% ± 0.24 | +0.11% | −0.32% ± 0.59 | +0.22% | −0.34% ± 0.51 | +0.45% |
| HYG | +0.17% ± 0.26 | +0.12% | −0.13% ± 0.48 | +0.25% | +0.03% ± 0.72 | +0.52% |
| EMB | +0.04% ± 0.31 | +0.13% | +0.14% ± 0.35 | +0.25% | +0.08% ± 0.63 | +0.52% |
| TIP | +0.17% ± 0.12 | +0.07% | +0.14% ± 0.21 | +0.14% | −0.28% ± 0.31 | +0.29% |
| TLT | +0.16% ± 0.40 | +0.11% | +0.69% ± 0.53 | +0.22% | +0.39% ± 0.71 | +0.48% |
| GLD | +1.43% ± 0.60 | +0.11% | +1.71% ± 0.74 | +0.21% | +0.91% ± 0.89 | +0.43% |

**Shown with P7-2 and P7-3:** the round trips.

| | round trips | lost money | mean, gross | net of 4 bp | net of 12 bp | on the base book, gross, all together |
|---|---|---|---|---|---|---|
| without March 2020 (recorded) | 33 | 24 | −0.32% | −0.36% | −0.44% | −0.2% of NAV |
| with March 2020 | 34 | 24 | −0.16% | −0.20% | −0.28% | +1.6% of NAV |
| without March 2020 and September 2008 | 32 | 24 | −0.38% | −0.42% | −0.50% | −1.2% of NAV |

At the other two timings of the plan the recorded mean is −0.17% (trade at that day's open) and −0.29% (next day's open).

**How the numbers were checked.** The whole calculation ran first on made-up returns with a known effect and recovered
it. With no effect, all three readings fell to 0.10 or less together in 7 to 9% of 300 draws. A second script, written
separately from the raw files, gave the same 41 alarms, the same slopes and every payoff to 0.0 bp. The base book rebuilt
from its saved weights correlates 0.999 with its saved returns. After the conclusion was committed I compared the rule with
goal G120's separate version: the same 41 alarms, out and back in on the same days, and payoffs inside the book that
correlate 0.99 with mine, alarm by alarm.

## 8. Conclusion

Recommendation: close
Reason: The curve inverts early (first or tied with VIX 30 in 10 of 19 cases), but the pressure and return links fail: the four funds' volatility does not rise after an alarm, they earn 2.35 bp a day while the gate is out against 2.11 bp while it is in, and a round trip without March 2020 loses 0.44% net of three times the cost, which is the plan's condition for closing; a recorded test would also pass only 11% of the time at the prior.
Concluded: 2026-12-13
Lead decision: close (lead, 2026-12-13), no trial. Outside March 2020 the rule lost money, the net gain rests on that one episode, and goal G120's separate calculation at the base book's costs agrees.
Remark, 2026-12-23 (G280): there is no net gain to rest on March 2020. With it the 34 alarms from 2008 to 2021 still lost 0.16% each on average, without it 0.32%. The close is unchanged.

The lead's words, 2026-12-13: "IDEA-089 关闭，不花试验。理由按你的证据：2008–2021 另外 33 次报警平均每次亏 0.32%（标准误 0.16%），24 次亏钱；收益集中在 2020 年 3 月一次；G120 按底仓成本独立复算，41 次进出日期一致、逐次盈亏相关 0.99，结论相同。"

Two directions stay on record as not tested and left for later, without a card; the rule is not to be tried again with another threshold ([close memo](../../../alpha_research/research/themes/stress-gate/close_memo.md), Next).

## 9. Failure review, added on 2026-12-13 after the close

*Written the same evening, at the owner's request. The verdict, the three looks and every number above stay as they are.
New here: a re-read of this study's saved round trips ([looks_display.json](data/looks_display.json),
[panels.json](data/panels.json)) and a comparison made in [IDEA-093's study](../2026-12-13_eda_liquidity_gate/eda.md).
Description only: no look, no ledger row, data to 2021-12-31. Round trips are in percent of the four funds in equal
weight, as above.*

**The idea.** In a run, option traders react within hours and bond funds that owe their investors cash need days to sell.
So when the VIX curve inverts, leave LQD, HYG, EMB and TIP, and come back once it has been calm for five closes.

### Where it failed

| link | the plan expected | found | result |
|---|---|---|---|
| who | the four funds trade 1.5 times their normal volume after an alarm | 1.30 times, and 1.13 on other days | weak |
| pressure | their volatility rises to 1.5 times that of the past quarter | 0.91 times, and 0.85 on other days | failed |
| trace | the curve rings first, and only in stress | first or tied with VIX 30 in 10 of 19 cases; in 22 of 41 alarms the VIX never reached 30 | half |
| **returns** | **the four funds lose after an alarm** | **2.35 bp a day while out, 2.11 bp while in; a round trip loses 0.32% on average and 24 of 33 lost** | **failed; this decided it** |

The returns link decided the close: 0.44% lost per round trip after three times the cost is the plan's own condition. The
pressure link says why. Volatility did not rise after the alarm, so there is no sign that anyone was still being forced to
sell, and nothing was left to step out of.

### Why, in the data

**The exits added up.** An exit gains the fall that comes after it and gives up the rise from the low to the buy-back.

| points, added over the exits | the 33 counted exits | without September 2008 too | March 2020 |
|---|---|---|---|
| fall avoided | +47.7 | +27.9 | +17.1 |
| rebound given up | −58.3 | −40.2 | −12.1 |
| gain before cost | −10.5 | −12.3 | +5.0 |
| three times the cost | −4.0 | −3.8 | −0.1 |

- **The fall is over when the alarm rings.** The four funds stood 0.8% under their month's high at the median alarm and
  fell another 0.3%. Nine times they did not fall at all, and in 18 of 33 cases the low came within two sessions. Only
  two exits saw a fall of more than 3%: 15 September 2008 (19.8%) and 3 February 2009 (8.2%).
- **In the real runs the way back is too slow.** The rule bought back 46 sessions after the low of 2008 and 30 sessions
  after the low of 2020. By then the funds had risen 22.6% and 14.6%. That is how a fall of 19.8% became a gain of 1.7%.
- **A perfect filter for false alarms would not be enough.** Sorted afterwards by the news, 20 scares lost 0.45% each and
  6 scheduled dates 0.56%. The 7 alarms that did belong to a run or a crisis gained 0.27% each, and only 0.03% without
  September 2008.
- **The most a better way back could bring:** bought back at the exact low every time, which nobody can do, an exit makes
  1.41% after cost, or 0.83% without September 2008.
- **A higher VIX does not confirm the alarm.** The 13 exits during which it reached 30 lost 0.40% each, the 20 others
  0.27%.

**Too few events to say more.** Outside March 2020 the counted sample holds one large run. Whatever separates it from the
other 32 alarms is read from a single case.

### Scope comparison

**Why these four funds?** The card took them as given and compared them with nothing. IDEA-093's study
did it afterwards, with this rule on a plain stand-in for the book (17 ETFs, five sleeves at equal risk, sized to 10%
volatility). It starts in June 2008, so three alarms of early 2008 are missing, and it trades at the next open. Every
number is a share of the whole mix after three times the cost; *average exit* is over the 29 outside the two runs, *four
funds* are its credit and TIPS sleeves.

| % of the mix | whole mix | four funds | stocks | Treasuries | TIPS | credit | commodities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| average exit | −1.08 | −0.48 | −0.18 | −0.35 | −0.20 | −0.28 | −0.06 |
| paid in 2008 | +10.45 | +8.64 | +1.50 | −1.13 | +4.31 | +4.33 | +1.43 |
| paid in 2020 | +11.05 | +6.31 | +2.93 | −3.55 | +1.06 | +5.25 | +5.36 |
| all exits added | −9.8 | +1.0 | −0.8 | −15.0 | −0.5 | +1.5 | +5.0 |

- **No choice pays outside the two runs.** The four funds lose less than the whole mix, mostly because Treasuries are not
  sold, and end about even over 13.6 years (+1.0%) with both runs known beforehand.
- **The data support three of the four.** LQD, HYG and EMB took 69% and 52% of the mix's loss in autumn 2008 and March
  2020, against 27% of its ordinary risk. TIP took 12% and 17% against 23%.
- **This reason was found after the fact.** The card named them because such bonds are hard to sell and because they had
  led the base book's loss of March 2020. It never asked whether another choice would do better.

### What to add

| rank | hypothesis | why it could work | what changes | chance to pass, rough | data |
|---|---|---|---|---|---|
| 1 | **Size these funds by their volatility in a run, with no alarm.** This is IDEA-090, on file with a committed plan | the book held 21% of its value in them at the median alarm and 46% in March 2020; the weight decided the loss, and the weight comes from everyday volatility | the sizing formula | 5% to 8% | in the lake; its EDA has not been run |
| 2 | **An alarm that sees the seller:** redemptions from bond funds, prices under net asset value | the curve shows fear, which passes in two days; redemptions take weeks | one more condition on the alarm | no estimate | not in the lake; the daily source I know of starts in April 2017 |
| 3 | **A way back read from the funds themselves,** for instance once they have stopped falling | in both runs the funds turned weeks before the curve was calm again | the buy-back only | under the line of 10%: 2022 to 2025 hold 3 squeezes, and a gate that sees 40% of them in time passes 8% of the time | in the lake |

The first has the best chance and needs no timing. The third belongs in the logged training sandbox only, with the rule for
choosing written before any return is read: it fits two runs and cannot be proved on our years. How the rough chances were
reached is in [IDEA-093's record](../2026-12-13_eda_liquidity_gate/eda.md#what-to-add). Another threshold, a shorter list
of funds or a VIX level on top of the same alarm stays closed.
