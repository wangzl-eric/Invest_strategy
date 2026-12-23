# EDA plan — IDEA-114 chasing money follows the calendar month (G279)

*Written 2026-12-23 by a workflow agent (G279, direction), before any data run (DX42). Commit this file before any
data are read. Anything added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. One series: the daily US momentum factor `Mom` of the Ken French library, 1963-01-02 to 2000-12-29.
Nothing before 1963 and nothing after 2000 is read. No check of this plan has been run.*

## 0. Known before any run, disclosed

**Where the question comes from.** IDEA-070 held 12-1 momentum across 77 equity ETFs only while recent winners had just
won. Momentum's rank IC was about 0.09 higher with the gate on than off when both were read at a month's last session, and
about 0.07 lower when read in mid-month (2001-02 to 2025-09, same shape in both halves). That was seen after the run, on 21 reading days.
It may be a real calendar effect or the luck of one reading day. Those years suggested the question, so they cannot
answer it.

**Who has read this factor here** (searched 2026-12-23: main, the unmerged branches, and the git history of
`mom_daily`):

| Study | What it read | Years | For what |
|---|---|---|---|
| `2026-12-20_simulation_calibration`, `calibration.py` | daily `Mom`, compounded to weeks | 1926-11 to 2021-12 | mean, volatility, Sharpe, skew and kurtosis, by 5- and 10-year window |
| the same folder, `recount.py` | daily `Mom` | windows from 1993, to 2021-12 | the t of the mean on daily, weekly and monthly returns |
| `2026-12-22_exploration_thinning-premia` | the **monthly** file | to 2025-09 | average pay by period |
| `verify_ken_french.py`, `verify_aqr.py` | whole files | all | data quality only |

- So the factor's **average pay** has been seen for every year. For example the Sharpe of each 5-year window from 1963
  to 2000 lies between about 0.7 and 1.2.
- **No study here has read whether the factor's return carries over, or on which day of the month.** For this question
  every year from 1926 is unread.
- **Years used: 1963 to 2000.**
  - 1926-07 to 1962-12 is treated as reserved. RES-002 names only `Mkt-RF` and `RF`, not `Mom`; the register would not
    stop a read, this plan does.
  - 2001 onward overlaps IDEA-070's sample and is not independent of it. It is never read here, not even as a picture.

**Published results on these very years, read before this plan was written** (sources on the card):
- Arnott, Clements, Kalesnik & Linnainmaa (2018), 51 factors, 1963-07 to 2016-12, sorted at month-end: one-month factor
  momentum earns 53 bp a month; started three sessions later it earns 37 bp. No other sorting day is reported.
- Nathan, Suominen & Tasa (2026): the **average** return of momentum is higher in the six sessions that end four
  sessions before month-end. In value-weighted deciles the gap to the other days is +2.6 bp a day in 1962–1980 (t 0.87)
  and +3.2 in 1980–2001 (t 0.84). In French's daily factor it is 5.51 against 1.36 bp a day over 1980–2025.
  This is an average by day, not whether a winning month carries over. It is a second month-end story, and §4 separates
  the two.
- Sias (2007), abstract: outside January, momentum earned 59 bp in ordinary months and 310 bp in quarter-end months.
- So 1963 to 2000 is unread here for this question, but not unread in the literature.

## 1. Objects and definitions, fixed now

- **Series.** $m_t = \ln(1 + \text{Mom}_t)$, dated on the day the return belongs to (`reference_date` of
  `french_daily`), never on the publication date. French re-forms the portfolios **every day** from prior returns
  (sessions 251 to 21 back), so the file has no month-end rebalancing of its own that could create the effect.
- **Sessions left, $k$.** The count of sessions after $t$ in the same calendar month, on the file's own calendar. The last
  session of a month has $k = 0$.
- **Past and next.** $P_t = \sum_{j=0}^{20} m_{t-j}$ and $N_t = \sum_{j=1}^{21} m_{t+j}$: 21 sessions back and 21 ahead.
- **Month-end reading day:** $k = 0$, one a month. It is the first moment at which the calendar month's result is
  complete, and the day IDEA-070 used.
- **Mid-month reading days:** $k = 8, 9, 10, 11, 12$, five a month. Five days, so that the comparison does not hang on one.
- **Neighbours:** the two sessions before and the two after the month's last ($k = 2, 1$ and the first two sessions of the
  next month). They are reported and used in the rules of §5, never in the statistic.
- **All other days** are drawn in the picture of slope by $k$ and decide nothing.
- **Edges.** A reading counts only if its 21 past sessions all lie in 1963 or later and its 21 next sessions all lie in
  2000 or earlier.
- **Halves:** 1963–1981 and 1982–2000, 19 years each. Mutual funds held 4.6% of US equity in 1980, 5.0% in 1982 and 24.4%
  in 2000 (French 2008, Table I), so a story about fund clients should be stronger in the second half.

**符号说明:** $m_t$ is the factor's log return on session $t$; $P_t$ is what it earned over the past month, $N_t$ over the
next; $k$ is how many sessions the month still has.

## 2. Economic chain

- **Who:** savers and their advisers who judge funds by the calendar month (monthly statements, monthly return tables),
  and managers who report and rebalance by the month.
- **Pressure:** after a month in which winners won, money moves in the following month out of funds that hold losers and
  into funds that hold winners. The funds scale the positions they already have.
- **Trace:** what moves the factor next is the last **completed** calendar month, not the most recent 21 sessions. In
  mid-month the month so far has not been reported and should carry less.
- **Returns:** the momentum factor's return over the next 21 sessions follows its past 21 more closely when read at
  month-end than in mid-month.

**How large the gap should be if the story is the whole truth.** Suppose each day of month $M+1$ responds only to the
return of month $M$, with total slope $b$.
- At month-end the past 21 sessions are month $M$ itself, so the slope is $b$.
- In mid-month half of the past window belongs to the month already completed and half to the one still running. The rest
  of this month responds to the first half, the start of the next month to the second. The slope is about $b/2$,
  wherever in the month the response falls.
- So the calendar story predicts a mid-month slope that is **positive and about half** of the month-end one. It does
  **not** predict a reversal in mid-month. IDEA-070's −0.07 would need a second cause even if this card is right.

## 3. Implications

`expected` is what each row shows if the idea is right, `refuted if` what it shows if it is wrong. Any number that pairs the past with what comes next is a counted look, so those rows are P7. The descriptive rows look at
the past window only.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `fund_share` | who | Fund clients became large holders within the sample | Published table only (French 2008, Table I); no run | share rises: 4.6% (1980) to 24.4% (2000) | already known; it fixes the halves and decides nothing | descriptive |
| `overlap_with_month` | pressure | The two groups of days see the completed month to different degrees | Correlation of $P_t$ with the last completed calendar month's return, by $k$; past only | 1 at $k=0$ up to the month's length, about 0.5 in mid-month (half the days are shared) | mid-month above 0.8: the groups do not differ and the looks are not run | descriptive |
| `equal_ruler` | trace | The slopes are measured with the same ruler | Standard deviation, skew and ten largest values of $P_t$, month-end against mid-month; past only | within 10% of each other | a gap above 25%: rank version leads, stated in `eda.md` | descriptive |
| P7-1 | returns | Carry-over is stronger read at month-end | §4 | slope at month-end positive and above mid-month | difference zero or negative | predictive |
| P7-2 | trace | The completed month matters, the running month less | §4 | completed month's slope above the running month's | running month's slope at least as large: carry-over follows recency, not the calendar | predictive |
| `flow_data` | failure: not measurable (clients stop acting by the month) | If clients act daily, the month loses its meaning | No daily fund flows in the lake. Only trace: the two halves inside P7-1 | stronger in 1982–2000 | as strong or stronger in 1963–1981: funds are not the payer | descriptive |
| `loser_rebound` | failure: `bear_rebound` | After a long market fall losers jump at the start of a month and a winning month is followed by a loss | The proxy needs SPY (from 1993) and the market of 1970–1992 is reserved (RES-001), so it is not computed. Trace inside P7-1: the ten worst next-21 windows, and how many were read after a winning month | few of them after winning months read at month-end | most of them at month-end after winning months: the gate would buy the crash | descriptive |
| `restless_factor` | failure: `high_vol` | When returns are wild the past month is noise | VIX starts in 1990, so the factor's own 63-session volatility stands in, and is called that: its top fifth against the rest, inside P7-1 | carry-over weaker in the top fifth | — (it sizes the failure) | descriptive |
| `after_publication` | failure: `post_2021` | Known and traded, the effect fades | Outside the window. Nothing is read; the final run on ETFs is the first place it can show | — | — | descriptive |

## 4. P7 predictive looks (counted; two of at most three)

**Setup for both looks.**
- One signal-ledger row each: card IDEA-114, family `xs_momentum`, evidence `novel`, `scope="time_series"`,
  `pooling="single"`, through `knowledge.shared.eda.predictive.run_look`. The code cuts the series to 1963–2000 before
  anything else. The look's statistic is replaced, for these calls only, by the ones below.
- Standard errors treat a calendar month as one observation: the terms of all reading days in a month are added up, then a
  Newey-West variance with a lag of two months is taken over months, because a mid-month window runs into the next month.
- One-sided, in the direction stated.

**P7-1, the difference of two slopes.** Fit $N_t = a_E + b_E P_t$ on month-end days and $N_t = a_M + b_M P_t$ on
mid-month days. The statistic is $d_1 = b_E - b_M$ with its $t$. Each group has its own intercept, so a difference in
average pay between days does not enter.

It also reports, under the same count:
- $b_E$ and $b_M$ themselves, and $b_M / b_E$ beside the predicted half;
- the picture of the slope by $k$, with the neighbours marked;
- the same with ranks (Spearman);
- the two halves;
- without quarter-end months (March, June, September, December read at their end), and without readings at the end of
  November, December and January (Sias: December, January and quarter-ends);
- with the first next session left out ($t+2$ to $t+21$), because a fund can only be bought at the next open;
- **where in the next month the carry-over falls**, for month-end readings: the first four sessions, the middle, the six
  sessions $k = 9$ to $4$, and the last four ($k = 3$ to $0$). New money buying winners points to the first; cash raised by
  selling losers before month-end (Nathan, Suominen & Tasa) points to the third;
- the average factor return on the same four stretches, as the control for that paper's result;
- the two failure rows of §3 that read next returns (`loser_rebound`, `restless_factor`).

**P7-2, the completed month against the running month.** On the mid-month days only, let $C_t$ be the return of the last
completed calendar month, $B_t$ the return of the running month up to $t$, and $R_t$ the return from $t+1$ to the month's
last session. $C_t$ and $B_t$ do not overlap. Fit $R_t = a + b_C C_t + b_B B_t$. The statistic is $d_2 = b_C - b_B$ with its
$t$.
- If money follows the calendar, $C_t$ is what clients have been shown and $b_C > b_B$.
- If returns simply carry over from the recent past, $B_t$ is nearer and $b_B \ge b_C$.
- A weak spot, stated now: if all the response comes in the first days of a month, it is over by mid-month and both slopes
  are near zero. P7-1's split by stretch shows whether that is the case. For this reason P7-2 can count against the idea
  but is not needed for it.

- P7-1: is the slope of the momentum factor's next 21 sessions on its past 21 larger when read at a month's last session than when read with 8 to 12 sessions left, 1963-01 to 2000-12, horizon 21 sessions, time_series
- P7-2: read with 8 to 12 sessions left in the month, does the last completed calendar month predict the rest of the month better than the running month so far, 1963-01 to 2000-12, horizon 10 sessions, time_series

(The line format wants one horizon: P7-2 runs to the month's last session, 8 to 12 sessions away.)

## 5. What the EDA will recommend (fixed now; the lead decides)

**Go on to an ETF rule** when all hold:
- $d_1 > 0$ with $t \ge 1.65$, and $b_E > 0$;
- $d_1 > 0$ in both halves;
- the average slope of the four neighbour days is above $b_M$ (not one lucky day);
- $d_1 > 0$ without quarter-ends, and without the readings at the end of November, December and January;
- $b_E > 0$ with the first next session left out;
- P7-2 is not against it: not ($d_2 < 0$ with $t \le -1.65$).

**Close** when any of:
- $d_1 \le 0$ or $b_E \le 0$. IDEA-070's month-end result is then recorded as the luck of the reading day;
- $d_1 > 0$ but the neighbour days do not support it. The same record is made;
- $d_2 < 0$ with $t \le -1.65$: carry-over is about recency.

**Narrow** in every other case. In particular:
- only quarter-ends carry it: the idea becomes quarterly window dressing, a new card;
- only 1963–1981 carries it: the payer named here is wrong, whatever the slope;
- $0 < t < 1.65$: a failure review (`/failure-review`) comes before any close.

A close or narrow needs the failure review of G132 in `eda.md`.

## 6. How a fund that can be held would use it (the next stage; nothing of it is run here)

- **The factor cannot be held.** It is long and short single stocks, before costs, and the library publishes it weeks after
  the month. It tests the mechanism, not a trade.
- **The rule it would support.** At the close of a month's last session, compare the month's return of a momentum fund
  with that of the market fund: MTUM against SPY, or IDEA-070's top third of the ETF pool against the pool. If momentum
  won, hold the momentum fund from the next open to the next month's end; if it lost, hold SPY. Never switch in mid-month.
  At most one switch a month.
- **What it must beat.** The momentum fund held all the time, at the same beta and at 10% volatility, after the screen's cost
  table, on Sharpe, largest drawdown and Calmar.
- **What could be lost on the way.** A long-only fund owns the winners only. If the carry-over sits in the losers, as the
  work on month-end selling suggests for the average, a fund holder gets little of it. The lake's factor is one number for
  both sides, so this EDA cannot tell. The six portfolios behind it are a separate French file, not in the lake.
- **Freshness.** MTUM trades from 2013-04-18, inside the years IDEA-070 read. A spec on ETFs counts IDEA-070's 21 readings
  by day of the month and this EDA's looks in `n_trials`; its only unseen data are the final run's months from 2025-10.

## 7. Standard panels

- **P1 signal and input audit** (required): sessions per month and per year, missing days, the ten largest daily moves,
  number of reading days per group; `equal_ruler` and `overlap_with_month`. Past window only.
- **P4 events, regimes and change over time** (required): the past-month return at month-end through time, share of winning
  months and mean length of runs by decade. Named regime proxies are not computed: SPY and VIX start too late and the
  market of 1970–1992 is reserved. Past window only.
- **P8 redundancy** (required): how often the sign of $P_t$ at month-end agrees with the sign of the factor's own past
  year, the slower state of Ehsani & Linnainmaa. No pool strategy has data before 2001 to compare with.
- **P2 linear relation:** not used. The market's return is reserved for 1970–1992, so no market beta can be taken out; said
  in the report beside every result.
- **P3 tails:** used only through `loser_rebound`.
- **P5 multi-asset rotation:** not used, one series.
- **P6 futures curve:** not used, no futures.

## 8. Not done here

- No check, panel or look has been run, and no return was opened to write this plan.
- No other month-end window, look-back, horizon or group of days will be tried. A different choice is a new card.
- No market, size or value return is read; no year before 1963 or after 2000.
- No simulated or resampled number and no pass chance enters any decision (DX155, DX156, DX165).
