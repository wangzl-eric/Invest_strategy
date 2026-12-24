# EDA — IDEA-114 chasing money follows the calendar month

*2026-12-24 · goal G290 · one series, the daily US momentum factor `Mom` of the Ken French library, 1963-01-02 to 2000-12-29 · both
predictive looks run once on the lead's release, ledger rows 109 and 110 · plan: [eda_plan.md](eda_plan.md), committed before any data (8c02eb6b) ·
notebook: [eda.ipynb](eda.ipynb) · page (Chinese): [2026-12-24_IDEA-114_追涨看不看月末_数据探索.html](2026-12-24_IDEA-114_追涨看不看月末_数据探索.html)*

Unit of the looks: a **slope**. 0.10 means that 1% more earned over the past window goes with 0.10% more over the next one. The factor is long
and short single stocks, needs no cash, is before all costs, and is not adjusted for the market (US stocks 1970-1992 are reserved).

**Which years are clean.** For this question 1963-2000 was unread before 2026-12-24 and is **used up now**. 1926-07 to 1962-12 (treated as reserved)
and everything after 2000 (it overlaps the sample that suggested the card) were not opened.

## 1. Economic logic

The card says that savers judge funds by the calendar month, so money chases last month's winners in the month after, and the last completed
month should say more about what comes next than the most recent days. The data say the reverse. In mid-month the completed month says
nothing about the rest of the month (slope −0.02), the running month does (+0.12), and the gap between them is −0.15 with t −2.25.
What little carries over from a month-end reading comes in the first four sessions after it and is gone later. That split separates nothing: the plan
(section 4) had named those four sessions as the place where new money buying winners would show, and a short-lived continuation of the last days looks the same.
A client who acts at once would also leave the completed month silent by mid-month, as it is. What he does not explain is the running month's +0.12, and that is
what meets the plan's rule for a close.

The payer is not shown to be absent: the lake has no fund flows, so whether money moves after a completed month is **untested**.
What is shown is that this factor's returns hold no evidence for the calendar month over plain recency.

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** dip_15_16 (trace), completed_against_running (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `fund_share` | who | fund clients became large holders within the sample | already known from a published table; it fixes the halves and decides nothing | holds — published (French 2008, Table I), not computed here | share_1980 0.046, share_1982 0.05, share_2000 0.244 |
| `overlap_with_month` | pressure | the groups of days see the completed month to different degrees (calendar only) | more than 0.8 of the mid-month window in the completed month: the groups do not differ, no look is run | holds — sessions counted from the dates; no fund flow is read, so the pressure itself is untested | month_end 0.977, k15_16 0.738, mid 0.477 |
| `equal_ruler` | trace | the past 21 sessions are equally spread out at month-end and in mid-month | standard deviations more than 25% apart: the rank version is then the statistic | holds | sd_month_end 0.0359, sd_mid 0.0364, gap 0.0138, skew_month_end -0.2, skew_mid -0.698, largest_month_end [0.1702, 0.1425, 0.1385, 0.135, 0.1167, 0.1127, 0.1114, 0.1082, 0.1074, 0.1001], largest_mid [0.2396, 0.2084, 0.2074, 0.2024, 0.2017, 0.1452, 0.143, 0.139, 0.133, 0.1319] |
| `month_end_against_mid` (P7) | returns | carry-over is stronger read at month-end than in mid-month (P7-1) | difference zero or negative | undecided | b_end 0.0399, b_mid 0.0304, diff 0.00945, t 0.149 |
| `dip_15_16` (P7) | trace | with 15 and 16 sessions left the slope is above zero, about 0.6 of the month-end one (P7-1) | zero or negative, as IDEA-070's dip | **refuted** — zero or below, not clearly: the story's curve is not there | b -0.0106, t -0.186, n 908 |
| `completed_against_running` (P7) | trace | the completed month matters, the running month less (P7-2) | the running month's slope at least as large | **refuted** — no support from the second look | completed -0.0244, running 0.124, t_diff -2.25, first4_share 1.46 |
| `flow_data` (P7) | failure:not measurable (clients stop acting by the month) | fund clients pay, so the difference is larger in 1982-2000 than in 1963-1981 (inside P7-1) | clearly stronger in 1963-1981 (gap between the halves at t -1.65 or lower): the payer named is wrong | undecided — no daily fund flows in the lake; the halves are the only trace and do not identify the payer | early -0.0114, t_early -0.121, late 0.0329, t_late 0.377, late_minus_early 0.0443, t_gap 0.344 |
| `loser_rebound` (P7) | failure:bear_rebound | the worst next months do not gather after winning months (inside P7-1) | more of the ten worst follow a winning month than winning months occur | holds — 1974-12-31, 1973-06-29, 1980-02-29, 1978-09-29, 2000-03-31, 1999-03-31, 1987-09-30, 1973-12-31, 1973-08-31, 1970-08-31 | after_winning 6, winning_share 0.601 |
| `restless_factor` (P7) | failure:high_vol | carry-over is weaker when the factor itself is wild (inside P7-1) | nothing: it sizes the failure | undecided — a size only, nothing refutes or confirms it; the factor's own 63-session volatility, top fifth of month-ends; not the VIX | wild -0.0857, t_wild -1.36, calm 0.17, t_calm 2.23, n_wild 90 |
| `after_publication` | failure:post_2021 | known and traded, the effect fades | cannot be seen here: nothing after 2000 is read | undecided — outside the window, not read |  |
<!-- eda-checks:end -->

**Each rule of the plan against its result** (plan section 5; read in this order, coded before the data as `decide`).

| rule | needed | result | met |
|---|---|---|---|
| **close if** the difference or the month-end slope is not above zero | $d_1 \le 0$ or $b_E \le 0$ | $d_1$ +0.009, $b_E$ +0.040 | no |
| **close if** the four neighbour days are not above mid-month | mean at or below 0.030 | 0.054 | no |
| **close if** the running month is clearly better | $d_2 < 0$ with $t \le -1.65$ | $d_2$ −0.148, t −2.25 | **yes: close** |
| go on 1 | $d_1 > 0$ with $t \ge 1.65$, $b_E > 0$ | t 0.15 | no |
| go on 2 | slope with 15 and 16 sessions left above zero | −0.011, t −0.19 | no |
| go on 3 | mid-month slope not negative | +0.030, t 0.53 | yes |
| go on 4 | second look supports, or silent with an early response | neither: the running month's slope is 2.2 standard errors above zero | no |
| go on 5 | 1982-2000 above zero and above 1963-1981 | $d_1$ +0.033 against −0.011 | yes, with t 0.34 for the gap |
| go on 6 | $d_1 > 0$ without quarter-ends, and without November to January | −0.060 and −0.024 | no |
| go on 7 | $b_E > 0$ with the first next session left out | +0.034 | yes |

**Reading the table.**

- **The month-end reading is not special.** The slope is 0.040 at month-end (t 0.78, 454 months) and 0.030 in mid-month (t 0.53, 2,270 days in 454 months). The
  story needed mid-month at about half; it is 0.76 of month-end. The plan's rival, a flat curve, is as good a description.
- **Nor is there much carry-over to place.** No single reading day reaches t 1.45. By sessions left the slope is +0.03 to +0.06 with 0 to 8 left, 0.01 to
  0.05 with 9 to 14, and −0.04 to 0.00 with 15 to 20.
- **The same days counted from the other end change sign.** The first two sessions of a month show +0.066 and +0.072; the days with 20 and 19
  sessions left, mostly those same days but only in long months, show −0.014 and −0.036. A curve by single day is that noisy.
- **The dip.** With 15 and 16 sessions left the slope is −0.011, t −0.19: the plan's reading is "the curve is not there. Not enough to call the dip
  real, enough not to go on".
- **Quarter-ends and the turn of the year** hold what small gap there is: without them the difference is negative.
- **The second look decides.** Both of its slopes are measured on the same days with the same yardstick.
- **The second look gave no support.** Its silence was allowed for only if both slopes were near zero; the running month's is not. The completed month alone (t −0.81, with an early
  response in the split) would have been the silent case: the close rests on the running month's slope.
- **Not known:** whether the second look's result stands in both halves. The plan declared the split by halves for the first look only, so it was not computed.
- **Ranks say the same:** month-end 0.083 (t 1.71), mid-month 0.054 (t 1.14), difference 0.029 (t 0.62).
- **The pressure link is untested.** `overlap_with_month` holds on the calendar alone: 0.98 of the window lies in the completed month at month-end, 0.74 with 15 and 16
  left, 0.48 in mid-month. No fund flow is read anywhere.

**Where the month-end slope falls in the next 21 sessions** (secondary numbers under the first look's count; they add up to 0.040).

| stretch | slope | t | average pay, basis points a day |
|---|---|---|---|
| first four sessions | +0.058 | 2.07 | 0.4 |
| middle | +0.007 | 0.23 | 4.7 |
| 9 to 4 sessions left | −0.003 | −0.12 | 5.3 |
| last four | −0.021 | −0.76 | 4.0 |
| running into the month after | −0.001 | −0.16 | — |

The average pay is low in the first four sessions and is no higher with 9 to 4 left than in the middle, so these years do not show the month-end cycle in the
*average* that Nathan, Suominen & Tasa report for 1980-2025. They found it small before 2001 too.

## 3. Standard panels

Run after both looks were recorded (`survey.py`, saved in `results.json`).

- **P1 signal and input audit:** 9,569 sessions, no missing value, no repeated day. Months have 17 to 23 sessions, years 226 to 254; 1968 has the fewest (the exchange
  closed on Wednesdays), and its 36 absent weekdays are closures, not gaps. Longest break 5 calendar days. Readings: 456 at month-end, 910 with 15 and 16
  left, 2,275 in mid-month; 454 and 2,270 of them have a full window on both sides. Eight of the ten largest days are in 1987-10 and 1999-04 to 2000-04. No clipping.
- **P4 events, regimes and change over time:** past-month return at month-end by decade 0.9% (1960s), 0.6% (1970s), 0.6% (1980s), 1.0% (1990s), 1.5% (2000, 12
  months). Share of winning months 58 to 62% in every decade: the state the card would trade has not drifted. SPY and VIX start too late for the named regimes.
- **P8 redundancy:** at month-end the past month has the sign of the factor's own past year in 61% of 444 months, against 56% if the two had nothing
  to do with each other (60% of months and 82% of years are positive). So the fast state is not the slow one of Ehsani & Linnainmaa.
- **P2, P5, P6:** not used (market reserved; one series; no futures). **P3:** only through `loser_rebound`.

**Post hoc: the factor itself** (not in the plan; no return is set after a reading). Monthly returns scaled to 10% volatility over the whole
window, for display only; before costs, no cash rate to take off.

| years | months | mean a year | Sharpe | largest fall | worst month | losing months |
|---|---|---|---|---|---|---|
| 1963-1969 | 84 | 8.3% | 1.14 | −9.2% | −5.2% (1967-01) | 39% |
| 1970-1979 | 120 | 6.8% | 0.63 | −15.8% | −11.6% (1975-01) | 39% |
| 1980-1989 | 120 | 6.9% | 0.71 | −13.8% | −8.1% (1980-03) | 38% |
| 1990-2000 | 132 | 11.7% | 1.05 | −17.2% | −7.4% (1999-04) | 39% |
| 1963-2000 | 456 | 8.5% | 0.85 | −17.2% | −11.6% (1975-01) | 39% |

How it did in the worst tenth of stock months is not shown: the market's return is reserved for 1970-1992.

**Post hoc: same-month facts against the economy** (same scaling; monthly averages of FRED series dated by the month they are about, so nothing here is a signal).

| state of the month | months | mean a month | standard error | losing months |
|---|---|---|---|---|
| NBER recession / expansion | 57 / 399 | 0.41% / 0.75% | 0.50 / 0.14 | 46% / 38% |
| inflation below 3% / 3 to 6% / 6% or more | 150 / 197 / 109 | 0.76% / 0.66% / 0.73% | 0.20 / 0.21 / 0.32 | 37% / 39% / 40% |
| funds rate over six months: down 0.5 or more / quiet / up 0.5 or more | 132 / 165 / 159 | 0.57% / 0.71% / 0.82% | 0.24 / 0.18 / 0.28 | 39% / 37% / 40% |
| funds rate minus inflation: below 0 / 0 to 3 / 3 or more | 69 / 234 / 153 | 0.36% / 0.84% / 0.66% | 0.29 / 0.20 / 0.23 | 43% / 39% / 36% |
| Baa minus Aaa: the 46 months of largest widening / all others | 46 / 410 | −0.58% / 0.85% | 0.54 / 0.14 | 48% / 38% |

Inflation and policy hardly matter. The credit line is the one that stands out, and it is one of thirteen groups looked at. The correlation with the month's change in Baa minus Aaa is
only −0.09 (−0.15 in 1963-1981, −0.01 in 1982-2000), and the median of the 46 months is +0.33%: a few large losses, 1975-01 first, make the mean. By calendar month (post hoc), January is the only month with a negative mean (−0.9%,
23 of 38 lost); December (+1.8%), June (+1.6%) and November (+1.4%) are the best. Data: Moody's Baa and Aaa yields via FRED (Federal Reserve Bank of St. Louis); copyright Moody's.

## 4. Failure conditions

- **`bear_rebound`:** not computed by its proxy (SPY starts in 1993, the market is reserved). Trace: 6 of the ten worst next-month windows followed a winning month, against 60% of
  months that were winning. The state neither avoids the crashes nor gathers them. Read: 1974-12-31, 1973-06-29, 1980-02-29, 1978-09-29, 2000-03-31, 1999-03-31,
  1987-09-30, 1973-12-31, 1973-08-31, 1970-08-31 (dates of the reading; the losses came in the month after).
- **`high_vol`:** VIX starts in 1990. With the factor's own 63-session volatility the slope is −0.086 in the wildest fifth (t −1.36, 90 months) and +0.170 in the rest (t 2.23,
  361). The plan lets this size the condition and nothing more.
- **`post_2021`:** outside the window.
- **Clients stop acting by the month:** not measurable. The later half's difference is 0.044 larger, t 0.34: undecided, the payer is not supported.

## 5. Spec choices

None. No spec, fund rule or gate follows. For any later card on momentum's carry-over: declare the reading day and show the neighbours, because single reading days
differ by 0.1 in slope with nothing behind it.

## 6. Economic case

- **Who** holds as published (fund clients held 4.6% of US shares in 1980 and 24.4% in 2000). **Pressure** is untested. **Trace** is refuted twice: the days with 15 and 16 left, and the
  completed month against the running one. **Returns** are undecided: a difference of +0.009 with a standard error of 0.063.
- The thesis predicted $b_C > b_B$; the sign is the opposite.
- A sceptic would no longer call the idea supported. He would add that carry-over at one month is weak in this factor on every day, so there is little for a calendar to sort.

**What it means for IDEA-070.** The plan's fixed sentence: **"Carry-over follows recency."** IDEA-070's rank correlation was about 0.09 higher with its gate on when read at a
month's last session, and about 0.07 lower with 15 or 16 sessions left. On 38 years that did not suggest it, the month-end reading beats the mid-month one by 0.009 in slope (t 0.15),
and the days with 15 and 16 left are slightly negative without being distinguishable from zero (t −0.19). So the month-end gap has no support here and no rule may rest
on it: reading that gate only at month-end would be a choice of the best of 21 days. This does not show that the gap was luck: the test used long and short single
stocks before 2001, before costs, and IDEA-070 held 77 ETFs after 2001. Its recorded screen read the gate every five sessions, not at month-end, so its recorded result and p-value
stay as they are; nothing of it was run or read again. If the gate is ever changed, these data lean towards a fresher window and against the calendar, and that would
be a new card with its own count.

## 7. Predictive looks

Predictive looks: 2

Both run once, on 2026-12-24, on commit b03cdb7e, clock 2000-12-29, family `xs_momentum`, one-sided as planned. Standard errors treat a calendar month as one observation.

| look | question | statistic | t | one-sided p | adjusted p in the family | n | ledger row |
|---|---|---|---|---|---|---|---|
| P7-1 | slope of the next 21 sessions on the past 21: month-end minus mid-month | +0.009 | 0.15 | 0.44 | 0.59 | 2,724 readings, 454 months | 109 |
| P7-2 | rest of the month on the completed month minus on the running month, read in mid-month | −0.148 | −2.25 | 0.99 | 0.99 | 2,275 readings, 455 months | 110 |

**Second reading (2026-12-24, after the result).** A second agent recomputed both looks from the raw zip file with its own code, 1963-2000 only: both looks, the halves of the first, the two
sets of left-out months, the first session left out, ranks, the days with 15 and 16 left and the neighbours agree with the ledger and the saved detail to every digit printed (six decimals for
slopes and errors). It is a check of the arithmetic, not a new look; no ledger row was added.

A third look was allowed and is not used. The split by stretch, the halves, the volatility split and the months left out are secondary numbers inside P7-1. They were declared, they
carry no count of their own, and none is a finding to build on.

## 8. Conclusion

Recommendation: close
Reason: The card needs the last completed month to say more about what comes next than the running one, and it says less: read with 8 to 12 sessions left, 1% earned in the completed month goes with −0.02% over the rest of the month and 1% earned in the running month with +0.12% (difference −0.15, t −2.25, 1963-2000, before costs), so by the plan's rule carry-over follows recency and not the statement date. Reading at month-end adds nothing measurable (+0.009, t 0.15), and whether fund clients' money moves at all after a completed month was not tested, because the lake has no fund flows.
Concluded: 2026-12-24
Lead decision: close (lead, 2026-12-24). By the plan's own rule: read in mid-month, the running month says more about the rest of the month than the last completed one. That is recency, and this factor gives no evidence for the calendar month beyond it. A client who moves everything within days of month-end is not ruled out. For [IDEA-070] this changes one sentence and no number: its month-end reading may not be called a finding, and its recorded PASS stays. None of the three ideas in section 9 is carded: the first trades every week and guesses its payer, the second rests on 90 wild months seen after the fact, and all three need data the lake does not have.

## 9. Failure review

### Where it failed

- **The deciding link is trace:** the completed month must say more than the running one. The line was a difference of $t \le -1.65$ for a close. It is −0.148 with t −2.25.
- **The second break is the curve.** The story says the days with 15 and 16 sessions left carry about 0.62 of the month-end slope. They carry −0.011 against 0.040.
- **Returns did not fail; they are empty.** The month-end minus mid-month difference is +0.009 with a standard error of 0.063. This row alone would have left
  the card at narrow. The second look closes it.

### Why, in the data

- **What carries over is young.** From month-end the slope is +0.058 over the first four sessions (t 2.07) and −0.018 over the other seventeen. In mid-month the running month, usually its last 9 to 13
  sessions, carries +0.124; the completed month, over for that long, −0.024. Both say that the response is over within days or a week or two. The first of the two also fits a client who acts
  at once after month-end; the second does not.
- **At month-end the two stories cannot be told apart.** There the completed month *is* the most recent month. The month-end reading looks best for either reason, which is why IDEA-070's
  reading at the last session could not separate them and why the second look was needed.
- **It is a state of calm markets** (secondary, sized only): +0.170 in the 361 calmer months, −0.086 in the 90 wildest. One would expect a payer who follows statements to go on in wild months; that is a judgement, not a result.
- **The bad cases do not separate.** Of the ten worst next months, 6 followed a winning month and 4 a losing one. That is the 60 to 40 of all months, so nothing in last month's sign tells the crashes apart.
- **The halves lean the story's way and mean nothing:** the difference is −0.011 in 1963-1981 and +0.033 in 1982-2000, with a gap of t 0.34.

### Scope comparison

The choices the hypothesis fixed: the reading day, the month as the unit, all months alike. Every row is saved detail of the first look, same series, same 21 sessions back and ahead, before costs.

| what is read | slope | t | months or readings |
|---|---|---|---|
| **month's last session (the card)** | **+0.040** | **0.78** | 454 |
| last session but one / but two | +0.048 / +0.030 | 0.90 / 0.51 | 455 / 454 |
| first / second session of the next month | +0.066 / +0.072 | 1.29 / 1.44 | 454 / 454 |
| 8 to 12 sessions left | +0.030 | 0.53 | 2,270 |
| 15 and 16 sessions left | −0.011 | −0.19 | 908 |
| month-end, by ranks | +0.083 | 1.71 | 454 |
| month-end, first next session left out | +0.034 | 0.72 | 454 |

| months kept | month-end minus mid-month | t |
|---|---|---|
| **all (the card)** | **+0.009** | **0.15** |
| 1963-1981 | −0.011 | −0.12 |
| 1982-2000 | +0.033 | 0.38 |
| without March, June, September, December | −0.060 | −0.69 |
| without November, December, January | −0.024 | −0.31 |

| read in mid-month, for the rest of the month | slope | t |
|---|---|---|
| **last completed calendar month (the card)** | **−0.024** | **−0.81** |
| running month so far | +0.124 | 2.21 |

The first two sessions of the next month are higher than the last of the old one, by less than one standard error. This ranks nothing and picks no better day.

### What to add

Ranked. Each would be a new card in `xs_momentum`, derived after results. None is tested here, and none may use this series and these years again.

1. **Read the most recent one or two weeks, not the month.** Mechanism: large orders are worked over several days, so a push between winners and losers goes on until the order is filled. Payer: the
   institution that must finish a large order and pushes the price against itself. What refutes it: the last ten sessions of a factor say no more about the next ten than the month before does, or
   the gain is smaller than the cost of trading every week. Data: the same factor for Europe, Japan and Asia, daily from about 1990 in the same free library (from memory, start dates not checked), not in the lake.
2. **Only in calm markets.** Mechanism: in calm times leadership changes slowly; after a shock the losers rebound. Payer: investors who sell winners too early. What refutes it: the split between calm and
   wild months disappears abroad. Data: as above. It rests on 90 wild months seen after the fact.
3. **Split winners from losers.** Mechanism: money that chases buys winners, cash needs sell losers; the factor adds the two together, and a fund holder owns only the first. Payer: for winners the late buyer, for losers the
   client who withdraws. What refutes it: the carry-over sits in the losers only, which no long-only fund can hold. Data: the six daily size-and-momentum portfolios of the same library, free, not in the lake.
   For 1963-2000 it would be a second reading of the same years.

What would test the pressure link itself: daily or weekly fund flows. The lake has none.
