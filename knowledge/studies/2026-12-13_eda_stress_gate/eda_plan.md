# EDA plan — IDEA-089 VIX-inversion gate on the base book's credit and inflation-linked sleeves

*Written 2026-12-13 by researcher etf-pairs-rv (lead goal G118, theme stress-gate, on the owner's hypothesis of
2026-12-12). Commit this file **before** running any data (DX42, design §3a step 3). Anything added after the first
data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only, plus the saved stages of the recorded base-book run `d8cba4eb`. Descriptive panels and checks read
to the exploratory cutoff 2025-09-30. A P7 predictive look reads the training period only, to 2021-12-31 (DX52).*

No value of this card's gate, and no return grouped by it, was computed before this commit. What was already known is
listed in §7.

## 1. Economic chain

- **Who:** funds that promise daily cash against bonds that are hard to sell (investment-grade, high-yield, EM-debt
  and TIPS funds), and levered holders who meet margin calls. In a run for cash they sell whatever still has a bid.
- **Pressure:** they all sell through dealers whose balance sheets are already full, so prices fall below value for
  days. Trading volume and volatility in LQD, HYG, EMB and TIP jump together.
- **Trace:** the option market prices the run first. One-month index protection can be bought in minutes, while fund
  redemptions and margin calls take days. So the VIX closes above the three-month VIX (VIX3M) before the forced
  selling peaks. The trace must come early (before VIX 30 and before the book's own trend gate) and be rare.
- **Returns:** LQD, HYG, EMB and TIP lose against cash over the 5 to 21 sessions after the gate turns on. Stepping
  aside pays if those losses exceed the rebounds missed on false alarms.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_abnormal_volume` | who | Holders trade for cash when the gate turns on | For each gate-on row: mean dollar volume of sessions $t$ to $t+9$ over the median of the 63 sessions before $t$, median over LQD, HYG, EMB, TIP; then the median over episodes. The same ratio on all other days beside it. Volume has a buyer for every seller, so this is weak evidence of forced selling | median ≥ 1.5 | median < 1.2 | descriptive |
| `who_weight_at_stake` | who | The base book still holds these sleeves when the gate turns on | Sum of the recorded book's effective weights of LQD, HYG, EMB, TIP on each gate-on row, 2007-12 to 2025-03 (the run's end). Weights only | median ≥ 15% of NAV | median < 10% of NAV | descriptive |
| `pressure_vol_rises` | pressure | Volatility of the four ETFs rises after the gate turns on | Realised volatility of the equal-weight composite over sessions $t+1$ to $t+10$ over that of the 63 sessions to $t$; median over episodes. Volatility only, no mean return. Training period only | median ≥ 1.5 | median < 1.2 | descriptive |
| `trace_signal_order` | trace | The inversion is the earliest of the signals a daily book could use | Per episode: sessions from the first inverted close to (a) the gate-on row, (b) the first VIX close above 30, (c) the recorded realised-volatility stress state (SPY, 21 sessions, 97.5% expanding quantile). Beside them the book's trend gate on the four ETFs at the gate-on row (mean level, 0 = already out), which uses prices up to that row only. Share of episodes that reached VIX 30 where the gate-on row is no later than (b) | ≥ 2/3 of them | under 1/2 of them | descriptive |
| `trace_round_trips` | trace | The gate trades only in stress | Round trips a year; length of the out spells; share of sessions out; re-entries followed by a new exit within 10 sessions | 2 to 3 a year, out 10 to 20% of sessions | > 6 a year, or out > 25% of sessions | descriptive |
| P7-1 | returns | The four sleeves lose against cash after the gate turns on | §4: score −1 on the gate-on row, 0 on every other row; composite excess return over the next 10 sessions. Shown with it: LQD, HYG, EMB, TIP, TLT, GLD at 5, 10 and 21 sessions | slope > 0 | slope ≤ 0 | predictive |
| P7-2 | returns | The sleeves earn less on the days the gate is out than on the days it is in | §4: score 1 while in, 0 while out; next-session composite excess return. Shown with it: every round trip with its gross payoff, cost, net payoff and whipsaw flag | slope > 0 | slope ≤ 0 | predictive |
| P7-3 | returns | Something is left for the gate to add to the recorded base book, whose trend gate already cuts these sleeves | §4: same score; the return is the NAV contribution of the book's own LQD, HYG, EMB and TIP weights over cash | slope > 0 | slope ≤ 0 | predictive |
| `fail_rates_rising` | failure:`rates_rising` | A slow rate shock does not invert the VIX curve, so the gate stays in | Gate-on rows and out sessions in May to September 2013 and in 2022; share of `rates_rising` sessions spent out. Signal only | close to none in 2013, few in 2022 | — (reported) | descriptive |
| `fail_v_shaped_scare` | failure:V-shaped scare | Many alarms are short scares that end before anyone is forced to sell | Share of episodes whose VIX never closes at 30 or above. It cannot be known at the gate-on row | about half | — (reported) | descriptive |
| `fail_no_warning` | failure:`vol_spike` | In a jump the loss is already taken when the second inverted close prints | Per episode: composite and SPY return from their highest close of the 21 sessions before, to the gate-on row (a return before the signal); share of episodes whose highest VIX close falls on or before the last close the gate used | the gate is late in under half | — (reported) | descriptive |
| `fail_policy_backstop` | failure:`qe_expanding` | A backstop ends the run while the gate is still out | Sessions from the episode's highest VIX close to re-entry; share of out sessions inside `qe_expanding`. Signal only; the price missed is in P7-2 | re-entry 2 to 6 weeks after the VIX peak | — (reported) | descriptive |

**Points the card must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date of every ETF, VIXCLS, VXVCLS, DTB3; sessions with a missing VIX or VIX3M close; ties (VIX = VIX3M); one visible-lag check that row $t$ shows the close of $t-1$ | reported |
| `filter_counts` | How sensitive is the count of trades to the fixed filter? | Round trips and share of sessions out for an entry filter of 1, 2, 3 inverted closes and an exit of 3, 5, 10. Counts only. The rule does not change whatever this shows | reported |
| `cost_per_round_trip` | What does a round trip cost? | The measured per-ETF cost of screen rule set 3 (`etf_costs`, 2 bp floor) at 1x; 3x; and 1x scaled by the day's high-low range over its 252-session median on each trade day, to 2025-09-30. Ranges only, no return | reported |
| `power_measured` | Pass probability at the unit of analysis | §6 | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage, ties, missing closes; the share of sessions out by year.
- **P4 events, regimes and change over time** — required. Every episode with its dates, length, highest VIX and a
  named event where one can be named (my attribution, checked against `knowledge/shared/eda/events.yaml`). Episodes
  without a clear cause are listed as such.
- **P8 redundancy** — required. Overlap and correlation of the out state with the recorded VIX/VIX3M > 1.10 gate, the
  recorded realised-volatility stress state, VIX above 30, `vol_spike`, and the base book's trend gate on the four
  ETFs. States only, no return.
- **P3 tails** — used for one purpose: exceedance correlation of LQD, HYG, EMB, TIP and SPY on the worst 5% of days,
  not grouped by the gate. It says how many separate bets one episode holds.
- **P2 linear relation** — not used. The relation of the gate to later returns is the subject of the three looks.
- **P5 multi-asset rotation, P6 futures curve** — not used. There is one state applied to four funds, and no curve.

## 4. P7 predictive looks (counted; at most 3)

Family `defensive_vol`, evidence tier `novel`. Each look is one signal-ledger row (verdict `EDA_LOOK`) and counts in
the family's BH and in a later spec's `n_trials`.

- P7-1: do LQD, HYG, EMB and TIP (equal weight, over cash) return less after the gate turns on than on all other days, horizon 10 sessions, time_series
- P7-2: do they return less on the sessions the gate is out than on the sessions it is in, horizon 1 sessions, time_series
- P7-3: does the recorded base book's own contribution from these four ETFs earn less while the gate is out, horizon 1 sessions, time_series

**Run rule.** The lead's brief asks for the answer to these three questions, so all three run whatever the power read
says. The power read decides the recommendation (§6), not the looks.

**What the ledger records.** March 2020 gave the owner the idea, so it cannot also be the evidence. In all three looks
the score is missing on every row whose forward window touches the span from the first inverted close of that episode
(2020-02-24) to its re-entry row. The recorded statistic is the one without it. Shown beside it and not recorded: the
number with March 2020, and the number that also leaves out the 2008 episode, whose outcome was partly known (§7).

**Reading a rare event.** A Newey-West $t$ on a variable that is 1 on thirty days out of 3,500 rejects too often. Three
readings go side by side and the conclusion uses the weakest:
1. the `run_look` $t$ (recorded);
2. a placebo: the score is shifted against the returns by every possible number of sessions, and the p-value is the
   share of shifts whose slope is at least as large;
3. one number per episode: mean over episodes divided by its standard error.

Words used for a look: *holds* = slope above zero and a one-sided p of at most 0.10 in all three readings; *undecided* =
slope above zero but not that; *refuted* = slope at or below zero.

**Shown with the looks, no claim attached:** the six ETFs at 5, 10 and 21 sessions (P7-1); the round-trip table and
the three execution timings of §5 (P7-2). None of these carries a p-value.

## 5. Fixed definitions (before any data)

- **Inputs.** VIXCLS and VXVCLS from FRED with the point-in-time lag of one day, so row $t$ shows the close of $t-1$.
  A session with no new value keeps the last one (as the recorded `vix_term_ratio` does). ETF daily total returns,
  opens, highs, lows and volume from `yfinance/bars/etf_us/1d`. Cash is DTB3 (point-in-time). The calendar is SPY's.
- **Inverted:** $VIX > VIX3M$ strictly. **Not inverted:** $VIX < VIX3M$ strictly. A tie is neither.
- **Gate (one rule, the same as goal G120's, not searched):**
  - *on* (the sleeves go to cash) at the first row where the last two visible closes are both inverted;
  - *off* (the sleeves come back) at the first row where the last five visible closes are all not inverted.
  - The two-close filter was set by the lead after counting that 60 of 122 inversion runs since 2007-12 lasted one day.
    No return was read for that choice.
- **Episode:** one out spell, from its gate-on row to its re-entry row. Two spells stay two episodes.
- **Composite:** equal weight of LQD, HYG, EMB and TIP, daily, each return in excess of cash.
- **Execution.** The looks use the tool's convention: position set at the close of row $t$, return from $t+1$. Two other
  timings are shown for the round trips:
  - (a) the rule as worded: closes to $t-1$, trade at the open of $t$;
  - (b) the review engine with FRED data: decision at row $t$, trade at the open of $t+1$.
- **Window.** From the first session on which EMB and both VIX series exist (about 2007-12-20) to 2021-12-31 for the
  looks and `pressure_vol_rises`; to 2025-09-30 for signal, volume, range and weight checks (2025-03-25 for the book).
- **Gross payoff of a round trip:** minus the compounded excess return of the composite while out.
- **Cost of a round trip:** two one-way trades. 1x is 2 bp one way per ETF (every measured cost of the four is below the
  2 bp floor). 3x is 6 bp. The range-scaled cost is 2 bp times the larger of 1 and the day's high-low range over its
  median of the 252 sessions before.
- **Whipsaw:** re-entry within 10 sessions of the exit with a negative gross payoff (bought back higher).
- **Book contribution** (P7-3): on day $t$, $\sum_i w_{i,t-1} \cdot r^{night}_{i,t} + w_{i,t} \cdot r^{day}_{i,t}$ over the four
  ETFs, less cash on the same weights, with $w$ the saved effective weights of run `d8cba4eb` (the weight in force after
  the open of $t$). The weights carry the book's own trend gate and monthly rebalance.
- **Crisis months:** the worst 10% of calendar months of the 60% SPY, 40% IEF book, as in `signals/condition.py`.

## 6. Prior and pass probability (written before any look)

**Unit of analysis:** the 60/40's crisis months inside the gate's history, the unit of the recorded condition tests
(`crisis_month_mean`, one-sided paired $t$ of gated minus ungated at matched volatility). `lead power` does not cover a
book-based condition, so the read is manual, as in IDEA-086 and IDEA-087.

**Prior.** Standardised crisis-month effect $d = \bar\Delta / s_\Delta$: central **0.20**, range 0.05 to 0.35; written
as a normal with mean 0.20 and standard deviation 0.12. It is my judgment from these recorded numbers:
- the same signal at 1.10 on an equity book, read at month-ends: $d$ 0.11 (`cond_vix_term_gate_equity_rp`, 21 months in
  14 episodes, FAIL); the realised-volatility gate: 0.09 (FAIL);
- the trend gate on the same equity book: 0.50 (PASS); the stock-bond correlation gate on the bond leg of the 60/40:
  0.30 (FAIL);
- raised above the two stress gates because this one acts daily. The recorded gates were read at month-ends: the VIX
  signal fired on 121 sessions but changed only 5 of 209 month-end weights;
- held down by two pieces of evidence against it. After a shallow inversion SPY rebounds on average (IDEA-047: +2.7%
  over 21 sessions at a ratio of 1.00 to 1.10, −1.8% above 1.10), and Fassas and Hourvouliades (2019) find higher, not
  lower, S&P 500 returns after an inverted VIX curve in 2010 to 2017.

**Pass probability.** The line is BH $p \le 0.067$, that is $p \le 0.067/k$ with $k$ the number of trials. With 21
crisis months and the noncentral $t$:

| true $d$ | $k$ = 2 (one look) | $k$ = 3 | $k$ = 4 (three looks) | $k$ = 5 (and the recorded VIX gate) |
|---|---|---|---|---|
| 0.05 | 0.053 | 0.037 | 0.028 | 0.023 |
| 0.10 | 0.082 | 0.058 | 0.045 | 0.037 |
| **0.20** | 0.170 | 0.128 | **0.104** | 0.088 |
| 0.30 | 0.303 | 0.241 | 0.204 | 0.178 |
| 0.35 | 0.384 | 0.314 | 0.270 | 0.240 |
| averaged over the prior | 0.199 | 0.157 | **0.132** | 0.115 |

Intuition: with 21 months, the effect has to be about a third of its own month-to-month noise before one test in five
would see it. The written prior is a fifth.

**The same question counted by episode is harsher.** Suppose 35 episodes: 9 large, where the gate saves $m$ on average
(standard deviation 4.5%), and 26 false alarms that cost 0.6% each (standard deviation 1.8%). These spreads are
assumptions. At $k$ = 4 the pass probability is 0.02 for $m$ = 3%, 0.09 for 5%, 0.15 for 6%, 0.24 for 7%. My prior for
$m$ is 3% (range 1 to 6%).

**So the pass probability is about 0.13, under the 0.20 line in force.** The EDA therefore cannot end in a screen
recommendation.

**Measured read** (`power_measured`, fixed formula, no look read): $n$ = the number of crisis months counted from the
data, $d$ = 0.20, $k$ = 4 and 5; and the average over the prior above.

**Recommendation rule, fixed now:**
1. No `spec` recommendation while the pass probability at the written prior is under 0.20, whatever the looks show.
2. `close` if, without March 2020, the P7-3 slope is at or below zero, or the mean net payoff of a round trip at 3x
   cost is at or below zero.
3. `conditioner` (kept on the card, no trial, waiting for more power) if both are above zero.

**What could raise the power** (the EDA checks the first two):
- more crisis months: at $d$ 0.20 it takes 44 months for 0.20 at $k$ = 4, about 37 years of data against 18. VIX3M starts
  in 2007-12, and a longer credit-spread signal (BAA10Y from 1986) would be a different card;
- more separate bets per episode: only if the four funds do not fall together (P3);
- a metric that reads the tail itself (drawdown, expected shortfall) instead of a mean. That is a change of gate
  metric, so it is the owner's decision;
- a daily gate in the test harness. `signals condition` multiplies the gate in only on rebalance rows, so a faithful
  spec on a monthly book needs that built first.

## 7. What was known before this plan (prior looks)

- **March 2020 in full, day by day** (the lead's notes of 2026-12-12, which I read): the book lost 7.3% from 9 to 18
  March, led by TIP, LQD and EMB, and regained 5.0% by 31 March. This is the discovery episode.
- **2008-09-15 to 10-31:** TIP −11.4%, LQD −12.0%, with the book at −1.0% because its trend gate was already out; the
  book in the 2013 taper (−1.8%) and in the first half of 2022 (−0.1%).
- **Signal counts to 2025-09-30:** 464 of 4,484 sessions inverted; 122 runs, 60 of one day; merged across gaps of three
  sessions, 35 episodes of at least three days, 9 of which reached VIX 40 and 17 never VIX 30. The order of the signals
  (VIX 30, Baa spread +25 bp) in nine named episodes. The filter and the exit were chosen after these counts and after
  March 2020, without reading returns after the signal.
- **IDEA-047's study** (data to 2025-03): SPY's next 21 sessions by bucket of VIX/VIX3M, and TLT and GLD on VIX-shock
  days.
- **Recorded trials on the same idea family, all FAIL, all on equities:** ledger rows 5 (the VIX/VIX3M > 1.10 gate on an
  equity risk-parity book), 6 (the realised-volatility gate on the same book) and 21 (the opposite trade, long equity
  after a VIX spike, IDEA-052).
- **Published, read for this plan:** BIS Bulletin 6 (March 2020: a scramble for cash from early in the month,
  investment-grade bonds hit hardest, discounts to net asset value above 5%, reversed after the Fed acted on 23 March);
  Campbell, Shiller and Viceira (2009) on TIPS in autumn 2008; Harvey and others (2018) on volatility scaling of
  credit; Fassas and Hourvouliades (2019) on the VIX curve and the S&P 500.
- **Goal G120** (another researcher) runs the same gate rule inside the rebuilt base book, on data that includes the
  years after 2021. I have not read its curves or results, and will not until the three looks are in the ledger.

## 8. Not in this EDA

- **The short variant.** The owner asked whether to be short on the signal. It would hold short positions in the same
  funds (short LQD, HYG or EMB, or long puts on them, or short credit through futures where listed) while the gate is
  out. Against holding cash it earns twice in a real run and loses twice on a false alarm, and it also pays the borrow fee and
  the fund's yield. Its worst day is a rescue or a sharp reversal while short: LQD rose 4.3% on 13 March 2020, in the
  middle of the run. Mean and noise double together, so the pass probability stays where it is while the worst case
  gets worse. It is a separate spec and a separate trial, and it should wait for the result of this one.
- **A long-volatility sleeve** waits for G117's data and sign-off.
- **Any tuning** of the filter, the exit or the threshold.
- **The idea's own return curve.** The EDA shows the recorded base book, 60/40 and SPY. The gated book's curve comes
  with a recorded test.
