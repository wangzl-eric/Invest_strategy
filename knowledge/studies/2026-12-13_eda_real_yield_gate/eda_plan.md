# EDA plan — IDEA-092 real-yield gate on the base book's bond sleeves

*Written 2026-12-13 by researcher event-flows (lead goal G119, theme rate-shock). Commit this file **before** running any
data (DX42, design §3a step 3). Anything added after the first data run goes into `eda.md` marked post hoc, never back
into this plan.*
*Data: lake only, plus the saved stages of two recorded runs (the plain risk-parity core and the trend-gated book).
Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7 predictive look reads the training period
only, to 2021-12-31 (DX52).*

**The owner said go on 2026-12-13: "都跑" (run all of it).** §9 says what that changes and fixes the details the first
version left open. It was written and pushed before any data was read: no bond return after a signal of this card had
been computed. §7 lists what was already known, including the dates on which a near-identical sign came on.

**In one paragraph.** The base book's three bond sleeves fall together when the 10-year real yield jumps. The card says:
once the yield has risen by more than a normal month's move, late sellers are still selling, so hold cash instead of
bonds until the rise stops. The question is whether bonds keep losing after that signal, or whether the signal comes when
the loss is over. Forty years of Treasury history that played no part in forming the idea answer first. If they say no,
the card closes. (The first version also left the second look unspent in that case; §9 changes that.)

## 1. Economic chain

- **Who:** holders who sell on a rule, after the price has moved: bond funds that meet redemptions once the loss is
  published, mortgage investors whose loans are repaid more slowly when rates rise and who sell Treasuries to bring
  their risk back down, funds that cut positions once volatility has risen, trend followers.
- **Pressure:** net selling of Treasury futures over the next one to three months. Mortgage bonds behave like longer
  bonds. Bond volatility stays up, so holders with a volatility target keep cutting.
- **Trace:** a rise of the 10-year yield larger than a normal month's move marks the start of that selling. It must come
  while a good part of the jump is still ahead, and it must not fire all the time.
- **Returns:** Treasuries, inflation-linked bonds and credit earn less than cash while the rise lasts, by more than the
  rebounds missed on false alarms.

## 2. Implications

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `who_slow_holders_sell` | who | Asset managers and leveraged funds cut their net long Treasury futures after an alarm | CFTC financial futures report, weekly Tuesdays, 2006-06 to 2025-09. Net long position of the two groups together in the 5-year, 10-year, ultra 10-year, bond and ultra bond contracts, weighted by fixed durations of 4, 6, 8.5, 12 and 17 years, over open interest weighted the same way. Change from the last report published before the alarm to 4, 8 and 13 weeks later, in standard deviations of all such changes; median over alarms. Asset managers alone beside it, because the leveraged funds' shorts also hold the cash-futures basis trade | 8-week median ≤ −0.25 | ≥ 0 | descriptive |
| `who_weight_at_stake` | who | The books still hold the three sleeves when the alarm comes | Sum of the weights of the seven bond ETFs on each alarm row, in the plain core and in the recorded trend-gated book, to 2025-03. Weights only | gated book: median ≥ 15% of NAV (the plain core holds about 70%) | gated book: median < 10%, its trend gate has already left | descriptive |
| `pressure_mortgage_extension` | pressure | Mortgage bonds behave like longer bonds after the alarm | Slope of MBB's daily return on the daily change of DGS10: the 63 sessions after the alarm over the 63 sessions that end 21 sessions before it (outside the jump). Median over alarms since 2007. Slopes only, no mean return | ratio ≥ 1.1 | ≤ 1.0 | descriptive |
| `pressure_volatility_rises` | pressure | Bond volatility is higher after the alarm, so volatility-targeted holders must cut | Standard deviation of the daily changes of DGS10 in the 21 sessions after the alarm over that of the 63 sessions that end 21 sessions before it. Median over alarms, 1963 to 2002 and 2003 to 2025 apart; beside it the implied volatility of the front Treasury bond option since 2010. No mean, no direction | ratio ≥ 1.15 | ≤ 1.0 | descriptive |
| `trace_early_enough` | trace | The alarm comes while a good part of the jump is ahead | The 29 jumps of 0.40 points or more dated in the review (low to high, with hindsight): sessions from the low to the alarm, share of the rise already gone, jumps never seen. Beside the review's fixed 0.25-point sign (25 of 29 seen, 49% gone) | ≥ 22 of 29 seen, median ≤ 50% gone | < 15 seen, or median > 67% gone | descriptive |
| `trace_round_trips` | trace | The alarm marks shocks, not every wiggle | Alarms a year, length of the out spells, share of sessions out, new alarms within 10 sessions of a return. The reference is a yield with no memory (§6, simulated): 3.3 a year, 20 sessions, 30% out, 9% | median spell ≥ 24 sessions, ≤ 4 alarms a year | > 6 alarms a year, or out > 45% of sessions | descriptive |
| P7-1 | returns | The 10-year Treasury earns less than cash after the alarm and until the rise stops, in years no episode came from | §4: score 0 while in, −1 while out; next-session excess return of the 10-year Treasury at constant risk, 1963 to 2002 | slope > 0 | slope ≤ 0 | predictive |
| P7-2 | returns | The plain core's own bond sleeves do the same, with the real yield as the signal | §4: same score on DFII10; next-session profit of the core's seven bond ETFs over cash, March 2012 to 2021 (§9). Run only if the slope of P7-1 is above zero (dropped in §9: it runs anyway) | slope > 0 | slope ≤ 0 | predictive |
| `fail_reversal` | failure:`rates_falling` | An alarm inside a falling trend of yields is the false one | Share of alarms that come within 63 sessions after a `rates_falling` day, by decade. State at the alarm only; the payoff by state is shown with the looks, without a claim | about a quarter | — (reported) | descriptive |
| `fail_dash_for_cash` | failure:`vol_spike` | In a dash for cash more of the jump is over when the alarm comes | Share of alarms that come while `vol_spike` is on; share of the rise already gone in the 8 jumps that began with the VIX above its three-month value, against the other 19 | a larger share gone in the 8 | — (reported) | descriptive |
| `fail_fed_buying` | failure:`qe_expanding` | While the Fed buys, jumps are rarer | Alarms a year and share of sessions out, inside and outside `qe_expanding`, from 2003. Signal only | fewer inside | — (reported) | descriptive |
| `fail_slow_rise` | failure:`hiking_cycle` | In an announced hiking cycle the rule trades back and forth | Alarms a year and new alarms within 10 sessions of a return, inside and outside `hiking_cycle`. Signal only | at least 1.5 times as many inside | — (reported) | descriptive |

**Points the card must settle** (descriptive):

| check | question | method | what decides |
|---|---|---|---|
| `coverage` | Do the inputs cover the window? | First and last date and gaps of DGS10, DFII10, DGS2, DTB3, the seven ETFs, MBB and the futures positions; one visible-lag check that row $t$ shows the yield of $t-1$ | reported |
| `nominal_matches_real` | May the nominal yield stand in for the real yield before 2003? | From 2004: share of alarms on DFII10 with an alarm on DGS10 within 10 sessions, and the reverse; share of sessions on which the two states agree. Signal only | ≥ 70% of alarms both ways. Below that, P7-1 speaks about nominal yields only and the conclusion says so |
| `filter_counts` | How sensitive are the counts to the fixed numbers? | Alarms a year and share of sessions out for a threshold of 0.75, 1, 1.25 and 1.5 normal months and a window of 10, 21 and 42 sessions. Counts only. The rule does not change whatever this shows | reported |
| `cost_per_round_trip` | What does a round trip cost? | Measured per-ETF cost of screen rule set 3 (2 bp floor) at 1x and 3x, at the core's weights on each alarm | reported |
| `power_measured` | Pass probability after the looks | §6 | §6 |

## 3. Standard panels

- **P1 signal and input audit** — required. Coverage, gaps, holidays; share of sessions out by year; the yield, the
  threshold and the alarms on a daily calendar axis with closed days blank.
- **P4 events, regimes and change over time** — required. Every alarm with its dates, length and a named event where one
  can be named (checked against `knowledge/shared/eda/events.yaml`); alarms a year by decade and inside each proxy of §2.
- **P8 redundancy** — required. Overlap and correlation of the out state with: the signs of IEF's 21-, 63- and
  252-session return, which are the three legs of the trend sleeve in the rebuilt base book (`base_book_v1`); the
  recorded trend gate on the seven ETFs; `rates_rising`; a positive 60-session stock-bond correlation; the VIX above its
  three-month value. States only, no return. If at least 80% of the out sessions already have a negative 21-session
  trend in IEF, the gate is mostly the one-month leg of that sleeve and the conclusion says so.
- **P2 linear relation** — not used. The relation of the yield's rise to later returns is the subject of the two looks.
- **P3 tails** — not used. The review already measured how the bond sleeves fall together (mean correlation 0.59).
- **P5 multi-asset rotation, P6 futures curve** — not used. One state applied to three sleeves, and no curve.

## 4. P7 predictive looks (counted; at most 3)

Family `ts_momentum`, evidence tier `novel`: the signal is the one-month trend of a yield, so it counts with the trend
screens and looks (ledger rows 1, 2, 3 and 47). Each look is one signal-ledger row (verdict `EDA_LOOK`) and counts in a
later spec's `n_trials`.

- P7-1: does the 10-year Treasury earn less over cash on the sessions the gate is out than on the sessions it is in, 1963 to 2002, horizon 1 sessions, time_series
- P7-2: does the plain core's own profit from its seven bond ETFs over cash do the same, March 2012 to 2021, horizon 1 sessions, time_series

**Run rule.** P7-1 runs first, before `trace_early_enough` and `trace_round_trips` are read, because the length of an out
spell already hints at the answer. P7-2 runs only if the slope of P7-1 is above zero *(dropped in §9: both run)*. No
third look.

**What each look can tell.** P7-1 is blind: no date, episode or number of this idea comes from before 2003. But those are
also the friendly years: before 2000 a move in yields tended to stay, since then it has tended to fade (§7). A yes there
does not carry over by itself. P7-2 reads the years the book lives in, but it is not blind: I have dated its jumps and
know when a near-identical sign came on in each. It can refute the card; it cannot prove it.

**Three readings of each look; the conclusion uses the weakest.**
1. the `run_look` $t$ (recorded);
2. a placebo: the score is shifted against the returns by 2,000 random offsets of at least 63 sessions, and the p-value
   is the share of shifts whose slope is at least as large;
3. one number per round trip: the mean payoff of stepping out over its standard error.

P7-2 leaves out the rows inside the review's three stretches of the training period (19 April to 12 July 2013,
29 December 2017 to 2 March 2018, 25 January to 16 April 2021): the score is missing there. The recorded statistic is the
one without them; the number with them is shown beside it.

Words used for a look: *holds* = slope above zero and a one-sided p of at most 0.10 in all three readings; *undecided* =
slope above zero but not that; *refuted* = slope at or below zero.

**A positive slope alone says little.** If there were nothing to find, it would be positive half of the time; at the
prior of §6 it is positive 78% of the time. A $t$ of 1.28 or more comes up 10% of the time by luck and 40% at the prior.

**Shown with the looks, no claim attached:** every round trip with its payoff before and after cost; the mean path of the
excess return 5, 10, 21, 42 and 63 sessions after an alarm; the payoff by decade, by the four failure proxies at the
alarm, and by who led the rise (the 2-year yield, so the Fed, or the 10-year alone; from 1977). None carries a p-value.

## 5. Fixed definitions (before any data)

- **Yield.** $y_t$ is DGS10 in P7-1 and DFII10 in P7-2 and every check from 2003, both from FRED with the point-in-time
  lag: row $t$ shows the value of the session before. A session with no new value keeps the last one. The calendar is
  the days with a DGS10 value in P7-1 and SPY's sessions elsewhere.
- **Normal month's move.** $M_t = \sigma_t \sqrt{21}$, with $\sigma_t$ the standard deviation of the last 252 daily
  changes of $y$ up to row $t$ (at least 200 of them).
- **Gate (one rule, not searched).** *Out* from the first row where $y_t - y_{t-21} > M_t$; *in* again from the first row
  where $y_t - y_{t-21} \le 0$. An **alarm** is the first row of an out spell; a **round trip** is one out spell.
  - Why these numbers: 21 sessions is a month, one standard deviation is the plainest "more than usual", and "the rise has
    stopped" is the plainest exit. They were set before any date of this rule was computed.
  - Why a multiple of volatility and not a fixed 0.25 points: yields moved several times as much a day around 1980 as in
    the 1960s, so a fixed number would be on nearly always in one decade and never in another.
- **10-year Treasury return (P7-1).** A ten-year par bond bought at yesterday's yield and valued at today's:
  $r_t = P(y_t;\ y_{t-1},\ 10-\delta_t) - 1 + y_{t-1}\delta_t$, with $P(y;c,m)$ the price per 1 of face of a bond with
  semiannual coupon $c$ and $m$ years to run, and $\delta_t$ the calendar days between the two dates over 365. Outcome
  dates are the yields' own dates, not the publication dates. Cash is the day-before DTB3, turned from a bank discount
  into a simple yield.
- **Constant risk (P7-1).** The excess return is multiplied by 10% over its annualised standard deviation of the last 63
  sessions, known at row $t$. Otherwise 1979 to 1982 would decide the look alone.
- **Core's bond profit (P7-2).** The daily profit of SHY, IEF, TLT, TIP, LQD, HYG and EMB in the recorded plain core (the
  ungated arm of `cond_thresh_disp_gate_track_a_rp`), less cash on the same weights, rebuilt from its saved weights as in
  the review (`episodes.py`).
- **Timing.** The gate decided on row $t$ earns the return from the close of $t$ to the close of $t+1$. With the
  publication lag that is one full session after the yield was observed.
- **Payoff of a round trip.** Minus the compounded excess return of what was sold, from the alarm to the return.
- **Cost of a round trip.** Two one-way trades. 1x is 2 bp one way (the measured cost of all seven ETFs is below that
  floor); 3x is 6 bp.
- **Window of the looks.** P7-1 from the first row with 252 changes (January 1963) to 2002-12-31. P7-2 from the core's
  first saved weights (29 February 2012; the first version said 2004, see §9) to 2021-12-31.

## 6. Prior and pass probability (written before any look)

**The test a spec would face** is the Sharpe test of `signals condition`: gated against ungated book at matched
volatility, one-sided, primary `sharpe`. `lead power` does not cover a book-based condition, so the read is manual:
the expected $t$ is the information ratio times the square root of the years.

**Prior.** Information ratio of the gated over the ungated book: central **0.15**, range 0 to 0.35; written as a normal
with mean 0.15 and standard deviation 0.12. It is my judgment from these numbers:
- the trend gate on the same sleeves adds 0.11 of Sharpe, with a standard error of 0.17 (goal G120);
- the same trend gate on an equity book left the Sharpe unchanged; it passed on crisis months;
- gating the bond leg of a 60/40 on its own trend had the wrong sign ($t$ −0.82, IDEA-086);
- timing Treasuries on their carry added 0.043 to the correlation with later returns that always holding them already
  has ($t$ 0.74, IDEA-049);
- a gate that knows nothing loses a little: 1,000 random gates on this core had a mean $t$ of −0.2 on the Sharpe test.

**Pass probability.** The line is BH $p \le 0.067$. A conditional test counts in the family of its base book, which
already holds two failed gates ($p$ 0.52 and 0.95), so with one or two looks the line is $p \le 0.067/3$, a $t$ of 2.0.
The harness starts when every ETF of the core exists: March 2012, because of CPER. That leaves 13.6 years to 2025-09.

| true information ratio | as coded: 13.6 years | a start in 2004 with the ETFs that exist: 21.3 years |
|---|---|---|
| 0 | 0.022 | 0.022 |
| 0.05 | 0.034 | 0.038 |
| 0.10 | 0.051 | 0.061 |
| **0.15** | **0.073** | 0.094 |
| 0.20 | 0.102 | 0.139 |
| 0.25 | 0.139 | 0.197 |
| 0.30 | 0.183 | 0.267 |
| 0.35 | 0.236 | 0.348 |
| averaged over the prior | 0.091 | 0.125 |

Intuition: over 13.6 years an information ratio of 0.15 gives an expected $t$ of 0.55, and the test asks for 2.0. The
information ratio would have to be 0.20 to reach one chance in ten.

**So the card starts under the 0.10 line for new ideas (DX130, owner, 2026-12-13).** (`lead prior` still prints the
older 0.20 line until goal G122's change is merged.) Only P7-1 can move it.

**How P7-1 moves it, fixed now.** Take the information ratio $\hat x$ of the gated over the ungated 10-year Treasury at
matched volatility and constant risk, 1963 to 2002 (40 years, standard error $1/\sqrt{40}$), and average it with the
prior by precision: $(0.15 \cdot 69.4 + \hat x \cdot 40)/109.4$. The as-coded pass probability reaches 0.10 if $\hat x$
is at least 0.28, a $t$ of about 1.8. At the prior that happens 26% of the time; if there is nothing to find, 4%. Using
the bond-only number for the whole book favours the card a little, because matching volatility also moves the other two
sleeves. P7-2 does not enter the average: the recorded test would read most of the same years again.

**Recommendation rule, fixed now.**
1. `spec` only if all four hold: P7-1 *holds*; the updated as-coded pass probability is at least 0.10; the slope of P7-2
   is above zero; its mean round trip is above zero after 3x cost.
2. `close` if P7-1 or P7-2 is *refuted*, or the mean round trip of P7-2 after 3x cost is at or below zero.
3. `conditioner` otherwise: kept on the card as an input for sizing the bond sleeves, no trial.

If P8 finds the 80% overlap with the one-month trend, the recommendation also says that the rebuilt base book already
holds this idea, whatever the looks show.

**What could raise the power:** a test that starts in 2004 with the ETFs that exist (a change of the harness, 0.094
before any look); a recorded test on the 60-year Treasury history itself (0.199 at the prior over 1962 to 2021), which
needs the lead's word that a return series built from yields may be tested; not more looks, which only raise the bar.

**The rule on a yield with no memory** (simulated, no market data; 60 paths of 41 years, normal and fat-tailed): out on
28 to 30% of sessions, 3.1 to 3.3 alarms a year, a median spell of 20 sessions, 8 to 9% of returns followed by a new alarm
within 10 sessions. A rule like this is out almost a third of the time even when there is nothing to see.

## 7. What was known before this plan (prior looks)

- **The review this card comes from** (goal G119, same researcher): five stretches of rising yields day by day, with the
  books' returns before and after the first day of each sign; the flat years 2014 to 2016; the ten deepest falls of the
  plain core.
- **When a near-identical sign came on.** For each of the 29 jumps since 2005, the review has the first day of a fixed
  rise of 0.25 points in 21 sessions and how much of the jump was gone: on for 12% of days, 25 of 29 jumps seen, half gone
  at the median. Inside a dated jump the yield rises further by construction. What I do not know: the dates of this
  card's own rule, what followed the alarms outside the jumps, and what bonds earned over all alarms.
- **Two kinds of jump.** 8 of 27 jumps began with the VIX above its three-month value; SPY lost 14.5% on average during those
  and gained 4.6% during the other 19. The row `fail_dash_for_cash` uses this split, so it is not a fresh test of it.
- **Random gates on the plain core** (`metric_null.py` of the review): the crisis-month test passes 10.1% of gates that
  are out half of the time, the Sharpe test 0.3%. This is why the primary is `sharpe`.
- **Recorded neighbours:** ledger row 47 (IDEA-086, the bond leg's own trend, $t$ −0.82); row 48 (its equity leg, FAIL,
  $t$ 1.47); rows 9, 16 and 19 (gates on the stock-bond correlation, on trigger dispersion and on volatility, all FAIL);
  row 10 (duration carry, PASS) and row 12 (priced policy path, FAIL).
- **Goal G118** (IDEA-089, read in full): after 33 VIX alarms from 2008 to 2021, stepping out of LQD, HYG, EMB and TIP
  lost 0.32% each; those funds earned as much while the gate was out as while it was in.
- **Goal G120** (read): 16 variants of the rebuilt book's components, on data that includes the years after 2021.
- **Published:** Hanson (2014) and Malkhozov and others (2016) on mortgage hedging (abstracts); Brooks, Katz and Lustig
  (2018) on the drift of bond yields after Fed decisions (abstract); Hanson, Lucca and Wright (*Liberty Street
  Economics*, 4 March 2019): the 10-year yield moved 0.56 with the one-year yield at every horizon from 1971 to 1999;
  from 2000 to 2017, 0.86 on the day and only 0.20 over twelve months.
- **Futures positions:** only the coverage of the CFTC tables was read, no value.

## 8. Not in this EDA

- **Being short bonds while the gate is out.** It doubles the mean and the noise together, so the pass probability stays
  where it is and the worst case gets worse. A separate spec and a separate trial, if ever.
- **Any tuning** of the window, the threshold or the exit, and any other trigger (breakeven inflation, the correlation).
- **The idea's own return curve.** It comes only with a recorded test.
- **Returns after 2021.** They are for the one recorded run, if there is one.
- **A cap on the bond sleeves as one group**, and short TIPS instead of TIP. These are design questions for the rebuilt
  base book. They need no forecast, so they need no look; they are in the review.

## 9. Amendments of 2026-12-13, before the first data run

**The go and the order.**

1. **Both looks run, whatever the first one says.** I had asked the owner whether to run the first look alone and close
   the card if it failed, or to wait. The answer was "都跑". So the condition in §4 ("P7-2 runs only if the slope of
   P7-1 is above zero") is dropped. Nothing else moves: a refuted P7-1 still closes the card, and P7-2 cannot bring it
   back.
2. **Treasury data before 2003 waits for goal G127.** That goal tests a base book on 1970 to 1992, the same Treasury
   history (researcher ml-lit-basis). Its design is committed first, so that nothing found here can shape it. The order:
   - first, the checks that read 2003 and later only and say nothing about what bonds earned after an alarm: `coverage`,
     the two `who` checks, `pressure_mortgage_extension`, `nominal_matches_real`, `cost_per_round_trip`;
   - then, once G127's design is on the remote, P7-1 and P7-2, in that order;
   - then everything else.

**Details the first version left open.**

3. **Start of the gate.** It starts *in*, on the first row with 252 daily changes: January 1963 for DGS10 on its own
   calendar, January 2004 for DFII10 on SPY's sessions.
4. **Bond price.** $P(y;c,m) = \frac{c}{y}\left(1-q\right)+q$ with $q=(1+y/2)^{-2m}$, so a fractional number of half-years is
   allowed and $P=1$ when the yield has not moved. The simple yield of a 91-day bill at discount $d$ is
   $365d/(360-91d)$.
5. **Constant risk.** The standard deviation known at row $t$ covers the 63 excess returns that end on the last yield
   shown at row $t$, so it stops one session before $t$.
6. **Placebo.** The gate's states are shifted in a circle against the returns by offsets drawn evenly from 63 to $n-63$
   (2,000 draws, seed 20261213). Returns and left-out rows stay at their dates.
7. **Round trips.** In P7-1 the payoff uses the constant-risk return, like the other two readings; the unscaled payoff is
   shown beside it. In P7-2 the rows inside the three stretches do not count, and a trip with no row left drops out. A
   trip still open on the last day of a window is closed there. The one-sided p comes from Student's t with one degree
   of freedom less than the number of trips.
8. **Information ratio $\hat x$ of §6.** Divide the gated and the ungated constant-risk return each by its own standard
   deviation; take the daily difference; its mean over its standard deviation, times $\sqrt{252}$. The recorded Sharpe
   test reads the same difference.
9. **Checks that cover two periods or two series.** `pressure_volatility_rises` holds only if both periods do and is
   refuted if either is. `trace_round_trips` is decided on DFII10 from 2004 to 2025-09; 1963 to 2002 stands beside it.
   `nominal_matches_real` is refuted if either share is under 70%.
10. **Other windows in `filter_counts`.** For a window of $w$ sessions the normal move is $\sigma_t\sqrt{w}$ and the exit
    reads the change over the same $w$.
11. **Who led the rise.** At the alarm, the 2-year yield led if its rise over the 21 sessions is at least that of the
    10-year.
12. **Proxies before SPY existed.** `rates_falling` and `hiking_cycle` are computed with the same formula on the yield's own
    calendar for 1963 to 2002. `vol_spike` and `qe_expanding` do not exist for most of those years and are left out there.
13. **Rows marked "reported".** They have no line to pass, so their result reads *undecided* whatever the number is.

**A mistake corrected (10:40 the same day, still before any data of the card was read).**

14. **P7-2 starts in March 2012, not in 2004.** The file of the plain core's saved weights has rows from January 2004, but
    they are empty until 29 February 2012, the first month-end on which all eighteen ETFs have the year of prices the
    weights need. §6 already says so (the harness starts in March 2012); §2, §4 and §5 said 2004. I saw it when I listed
    the dates of the file. The rule "from the core's first saved weights" stays, so the window is March 2012 to
    December 2021, 9.8 years before the three stretches are left out. Extending it backwards would need a book nobody has
    recorded. The first look is not affected. The weights of the plain core in `who_weight_at_stake` and
    `cost_per_round_trip` start on the same date.
