# Plan: do daily flow features from CME futures make the trend score and the alarm gate more accurate?

*Written 2026-12-15 by researcher base-book-components (lead goal G136), before any flow feature was joined to a return.
Seen so far: how many rows have a value, and how many falls each definition gives. Both are counts.*

**Owner, by voice, 2026-12-14:** "做出一些更好的信号…看看能不能怎么让趋势能够更加准确…是不是能让门控也更加准确". Typed 2026-12-15: "今晚开始".

**Status.** Sandbox (DX136): no trial, no screen, no review, no ledger row, no pool entry, no gate or config file touched. Data to
**2021-12-31** only; the table's reader gets `end=` for this, so a later row is never read. Every look has a line in `sandbox_log.jsonl`.
Everything below is in sample. What looks good is a card to propose, not a result.

## 1. The chain, and where it can break

1. **Who.** Holders who sell for another reason than their view: funds that size by volatility, leveraged funds, margin calls, funds that owe cash.
2. **Pressure.** They are too big for one trade, so they sell for days, and dealers step back from one-sided flow.
3. **Trace.** They trade the futures first, the deepest and cheapest market. It shows there as net selling, one-sided volume, falls late in the day and in
   US hours, bigger moves inside the day, and money going into Treasury futures.
4. **Returns.** As long as they sell, the price keeps falling. When they are done, it comes back.
5. **Why before the score.** The score averages trends over 8 to 320 sessions and is read at month-ends. A fall of eight sessions is over before it moves.

**Where it can break.** (i) Link 4 may have the opposite sign: whoever buys from a forced seller is paid by the rebound, so heavy selling can mark the low.
(ii) News moves the price at once and nobody is forced. (iii) The table *estimates* buying and selling from prices, so a feature may only repeat the
fall itself. Because of (i) every test is two-sided, and a sign opposite to the plan is said in the same sentence as the number.

## 2. Features: six, high = pressure against the asset

Rows of the front contract, the last five rows with at least three that have a value. Each is then measured against its own past: (value minus mean) over standard
deviation of the 252 rows before it, at least 126. NaN rows stay NaN.

| feature | from the table | mechanism in one line | sign I expect with the next return |
|---|---|---|---|
| `sell5` | minus sum of `signed_volume` over sum of `volume` | a big seller needs days, so net selling lasts | minus |
| `vpin` | `vpin` of the last row | dealers who are run over on one side step back, and the next order moves the price more | minus |
| `hour5` | minus mean `last_hour_return` | who must be done by the close does not ask for the price; that push is usually given back | **plus** |
| `rvjump` | mean `realized_vol_ratio` | funds that size by volatility sell in the days after it jumps | minus |
| `day5` | minus (mean `day_return` minus mean `overnight_return`) | falls made in US hours come from funds selling, overnight falls from news | minus |
| `flight5` | (`sell5` of ES minus `sell5` of ZN), both measured as above, over root 2 | stocks sold and Treasuries bought is a run for safety; both sold is a rates shock | minus |

Left out: `down_up_volume` (a copy of `sell5`), `vwap_gap` (close to the day's own return), last-hour volume share (no direction).

**Lag, the same everywhere.** Row *t* is complete at 17:00 New York, after the cash close. It is used at the close of session *t+1* and traded at the open of
*t+2*. This is how the bench treats VIX.

**Map.** ES → SPY, IWM, EFA, EEM, EWJ. ZN → IEF, TLT (with `flight5` turned around). GC → GLD. CL → USO. Four groups; each counts once. NQ and RTY see the
same falls as ES and are not used. LQD, HYG, EMB and TIP have no future, and that is where the book lost in March 2020. So (a) cannot repair that loss.

## 3. Sample and cases

Sessions 2011-01-03 to 2021-12-31 (2,769). The year before feeds the yardstick. The May 2010 flash crash is not in the table.

- **Fall day:** the ETF's return over three sessions is at or below -1.5 times its normal three-session standard deviation (63 sessions, ending before those three).
  Counted: SPY 191 days in 61 separate falls, IEF 182 in 67, TLT 177 in 79, GLD 185 in 73, USO 232 in 64. I take 1.5 and not 2 because IDEA-094 died of 13 cases.
- **Out day:** a session on which the book's last month-end score for the ETF is 0 (SPY 9% of month-ends, USO 54%).
- **Next return:** what the action trades. Sold at the next open, bought back at the open ten sessions later, over cash, in units of normal volatility.

**Power.** With about 66 falls in each of four groups the average rank correlation has a standard error near 0.06. The best of six reaches about 0.15 by luck, so a true
relation must be about 0.20 to be seen four times in five. That is large for a daily signal. **A "no" here means "not big", not "zero".**

## 4. Looks

**Look 1, leave faster.** On fall days: rank correlation of each feature with the next return, inside each group, then the mean of the four groups. The number that counts is
the largest of the six in absolute size.
**Look 2, return faster.** The same on out days.
**Look 3, the gate, many cases.** Fall days of the credit basket (LQD, HYG, EMB at the book's own weights inside the sleeve). What is predicted is the payoff of the recorded
action: credit into IEF of the same 63-session volatility for 20 sessions. Features from ES, and `flight5`.
**Look 4, the gate, recorded alarms.** The 39 alarms of IDEA-094 from 2011 on, 9 of them true by the recorded label (23%). Each feature gets the recorded waiting rule (act at the first
close within ten sessions at or above a line) and **the same number of exits as the 1.10 line**. Compared: true alarms among the exits, F, and whether the two alarms
that mattered stay (2011-07-28 paid 4.5%, 2020-02-27 paid 6.7%). With 9 true ones this look can only support look 3.

**Luck.** The features are moved against the prices by *k* sessions, around the end, for every *k* from 126 to 2,643. Each of these 2,518 worlds gives its own best of six.
Luck = the share of worlds whose best is at least as large as ours.

**References on the same days, no new data:** depth of the fall; five-day against 63-day volatility from daily closes; VIX over VIX3M.

**How I will read it.**

| verdict | looks 1 and 2 (trend score) | look 3 with look 4 (gate) |
|---|---|---|
| **yes** | luck at most 2.5% (two tests), larger than each reference, same sign in three of four groups and without 2020 | luck at most 5%, larger than VIX over VIX3M, and in look 4 more true alarms than the 1.10 line with both that mattered kept |
| **no information** | luck above 10% in both | luck above 10% |
| **unclear** | anything else | anything else |

A feature that loses its relation when one named fall is taken out is reported as helping in one event only. Checks that decide nothing: 21 sessions in place of ten; falls of 2 standard deviations.

## 5. On the bench

Same book, costs and next-open fills as G134. The best feature of each look becomes one rule, whether it passed or not, so that the page has its curve.

| row | rule |
|---|---|
| `leave` | a fall day with the feature on the bad side of its group's median on fall days: sell that ETF, ten sessions |
| `return` | an out day on the good side of the group's median: hold the ETF at half its core weight until the reading turns |
| `leave_oy`, `return_oy` | the same, but feature, side and median come from the **other ten years** (11 sessions cut at each edge) |
| `gate` (on trend and core) | look 4's rule with the best feature of look 3; credit into IEF, 20 sessions |
| *references, cannot be picked* | `every_fall`: sell on every fall day. `reread`: read the recorded score again on every fall day. `half_always`: never below half. `deep`: the 1.10 line. `known`: sell only when the next ten sessions do lose money (uses the future, shows the ceiling) |

**Improves the book** = the version from the other years has a 95% interval above 0 for the difference in excess return at 10% volatility, stays above 0 without 2020, and beats
`every_fall` and `reread`. Anything less is "not shown".

## 6. Named falls, as description

2011-08, 2015-08, 2018-02, 2018 fourth quarter, 2020-03, each from SPY's high to its low. For each: when the first fall day came, when each feature first stood at 2 or more, when the
recorded score was cut, and what SPY had lost by then. Beside it, how often a feature stands at 2 on any day of the sample.

## 7. Short tables, only after looks 1 to 5

(b) A stop on day three or four of a stock fall: logistic regression on the ETF's own terms (one, two and three-to-five day returns, volatility jump, distance from the 63-day high), on the
six features, and on both; a year left out each time, in sample beside out of sample, shifted dates as reference.
(d) On all days: does a feature go with the *size* of the next ten sessions or with their *sign*? The size also after the ETF's own past volatility is taken out.

If looks 1 to 4 show nothing, the page says so and the search stops. No other feature, window or line is tried.
