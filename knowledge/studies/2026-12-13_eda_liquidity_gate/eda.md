# EDA — IDEA-093 gate the whole base book when everyone needs dollars at once

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. Made-up markets are no evidence (DX155). IDEA-093, reason in force: 24 of 28 alarms were false, those exits lost 1.49% each, and both looks had the wrong sign (t -1.08, -1.48).

> **Note, 2026-12-21 ([G197](../2026-12-19_eda_commodity-trend-carry/signoff_reread.md)).** Three things here use daily pysystemtrade prices, which are outside that data's sign-off: the one squeeze counted
> in 1993-2007, the check that the older signs match the full ones, and the chances to pass with 1993-2007 added.
> The `close`, the squeezes from 2008 on, both looks and the alarm and scope tables do not: they use ETFs, VIX and FRED. No number below was changed.

*2026-12-13 · researcher etf-pairs-rv, goal G131, theme liquidity-gate · all four steps done; scope comparison and
failure review added the same evening, at the owner's request; my recommendation was `close`; the lead closed the card on 2026-12-22
(section 8) · data of the seen years, 2008 to 2021; from 2022 to 2025-09-30 and from 1993 to 2007 only the number of
squeezes was read · plan: [eda_plan.md](eda_plan.md), committed before any data (2db358b8, changed
once before the data in 3711ce4f) · interactive page, in Chinese: [report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html](report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html) (download it to open) · tree
model: [eda_ml.md](eda_ml.md), [controls.md](controls.md) · code: [checks.py](checks.py), [liq_rules.py](liq_rules.py),
[liq_inputs.py](liq_inputs.py), [liq_panels.py](liq_panels.py), [liq_model.py](liq_model.py), [liq_looks.py](liq_looks.py), [liq_scopes.py](liq_scopes.py)*

## Summary

### Conclusion

**Protecting another part of the book does not rescue the gate.** IDEA-089 protected four bond funds and never compared
them with anything else. Here the recorded alarms are held fixed and only what they protect changes: the whole mix, each
of its five asset classes, or those four funds. Outside the two known runs (autumn 2008 and March 2020) an exit loses
money on average under all three rules and for every choice, 21 of 21. The choice changes only how much.

**Why those four funds? The data support three of them.** LQD, HYG and EMB took 69% and 52% of the mix's loss in the two
runs, against 27% of its ordinary risk. TIP lost no more than its share. This reason was found afterwards; nobody had
checked it when the four were chosen.

**The link that failed is the last one: after an alarm the market does not keep falling.** Outside the two runs the
owner's pair (VIX curve inverted and a strong dollar) left 24 times. At the median the mix fell another 0.5%, was at its
low after two sessions, and had risen 1.7% when the gate came back, ten sessions after it left. There are also too few
squeezes to prove any gate: 4 from 2008 to 2021 and 3 from 2022 to 2025. A final run on those 3 would pass 8% of the time;
the line is 10%.

**I recommend `close`, and a next step that needs no alarm:** size the quiet bond funds by what they do in a run. That is
IDEA-090, whose plan is already written. (My recommendation was to close; the lead closed the card on 2026-12-22.)

How sure: counts and payoffs are exact for this definition. The verdict on the pair rests on 24 exits, the one on the five
signs on only 2, and the finding about credit on two runs. Two runs show where the loss was, not where the next one will
be. The 8% rests on my prior that a good gate sees 40% of squeezes in time; at 60% it would be 22%.

### When each number was made

| what | kind | made on | data to |
|---|---|---|---|
| Squeezes, readings, alarms, panels, controls: [eda_results.json](eda_results.json), [panels.json](data/panels.json), [controls.json](data/controls.json) | new analysis | 2026-12-13 | 2021-12-31; counts of squeezes alone for 1993 to 2007 and 2022-01 to 2025-09 |
| What every alarm paid, and the two recorded statistics: [looks.json](data/looks.json), [p7_looks.json](p7_looks.json) | new analysis, two counted looks (signal ledger rows 57 and 58), run once on the lead's word | 2026-12-13 16:47 SGT | 2021-12-31 |
| Every recorded exit split by what is protected, what each fund lost, the review case by case: [scopes.json](data/scopes.json) | new analysis of the recorded exits: no new rule, no threshold, no ledger row | 2026-12-13, evening | 2021-12-31 |
| What a timely exit kept: [looks_split.json](data/looks_split.json) | new analysis, added after the looks to read them | 2026-12-13 | 2021-12-31 |
| Plain core: the base book without its trend gate, ungated arm of `cond_thresh_disp_gate_track_a_rp` | re-read of a recorded test's saved weights and returns, no new backtest | test of 2026-11-07 | used to 2021-12-31 |
| Trend book `rp_trend_book_v1`, run `d8cba4eb` | re-read of a recorded run, no new backtest | run of 2026-11-04 | used to 2021-12-31 |
| 60/40 and SPY | computed from adjusted closes in the lake | 2026-12-13 | used to 2021-12-31 |
| A backtest of the gated book | **not run.** It comes only with a recorded test, and none is proposed | | |

**Assumptions.** A decision is made at a close, sees ETF bars to that close and FRED values to the day before, and trades
at the next open. Returns are over cash (3-month Treasury bill). An exit sells the whole book and buys it back; it pays
three times each ETF's measured cost, as the plan asks. The two recorded books are net of IBKR Tiered commission and 5 bp
of slippage, monthly. The 60/40 is reset monthly at 5 bp on what it trades; SPY is buy and hold without cost.

### What the rule is

The gate protects the whole book (owner's decision, plan §5.1). The yardstick is a plain stand-in for the book's core:
five sleeves (stocks, Treasuries, TIPS, credit, commodities) at equal risk, 17 ETFs, calmer funds heavier inside a sleeve,
sized to 10% volatility.

- **Squeeze day $t$:** over the next ten sessions the mix loses at least 4%, at least four of five sleeves lose, the broad
  dollar rises by at least one ordinary ten-session move, and so does the Baa spread.
- **The owner's pair:** out when VIX ≥ VIX3M and the dollar's ten-session rise is larger than on 80% of all earlier days.
  **The five signs:** out when the average of five readings reaches 0.80. Both return when the average of their own
  readings falls under 0.50.
- **VIX alone, for reference (IDEA-089's rule):** out after two closes in a row with VIX above VIX3M, back after five
  closes below it.
- **What an exit pays when only the funds $S$ are sold:** $-\sum_{i \in S} \sum_t V_{t-1} w_{i,t} r_{i,t} - c_S$, with
  $V$ the value of the mix (1 at the exit), $w$ the weight, $r$ the return over cash and $c_S$ the cost of those funds. The
  five sleeves add up to the whole exactly.

*Intuition:* at 10% volatility an ordinary fortnight moves the book by 2%, so 4% is two of them. The dollar shows that
cash was wanted; the spread separates a need for cash from a plain rise in yields. Five thermometers that agree are
rarely all wrong, but they also agree rarely. An exit is insurance: it pays what the sold funds would have lost, and costs
what they would have earned.

### Where it failed

The idea was a chain: holders who need dollars (who) sell whatever has a bid (pressure), the signs of it rise together
(trace), and the whole book goes on falling for about two weeks (returns). The returns link decided the result.

| link | expected | found | result |
|---|---|---|---|
| who | funds and margin accounts sell at once | the four bond funds trade 2.5 times their normal volume in a squeeze (1.15 on all days); asset managers cut stock futures but added Treasury futures | half |
| pressure | bonds that are hard to sell lose more than Treasuries of the same duration | they did in all four squeezes; at the median LQD by 4.7%, HYG 5.2%, EMB 4.7%, TIP 1.6% | holds |
| trace | signs that are high together mean a squeeze | both known runs were caught in time, neither of the other two squeezes was; 24 of the pair's 28 alarms are false | half |
| **returns** | **the mix keeps falling after an alarm** | **outside the two runs an exit loses 1.49% on average and 5 of 24 gained** | **failed; this decides it** |
| proof | unseen years can tell skill from luck | they hold 3 squeezes and all 3 must be caught: 8%, against the line of 10% | failed |

The first three links can all be right and the gate still loses money. It measures that people are afraid now. To earn
anything it has to know that prices will fall further. The recorded statistic says the same: outside the two runs the mix
earned 3.6 bp a day over cash while the pair was in and 7.7 bp while it was out, a gap of −4.1 bp with $t$ = −1.08, where
a useful gate needs a positive one. A $t$ smaller than 2 means the gap may be chance, so the claim is "no sign that it is
worse after an alarm", not "it is better".

### Scope comparison

**The same alarms, seven things to protect.** Every number is a share of the whole mix, after three times the cost, so one
class alone gives small numbers by itself. Read the sign and the last two rows. *Breaks even* is how often a run must come
for the rule to pay for itself. IDEA-089's four funds are exactly the credit and TIPS sleeves of the mix: one column.

**VIX and dollar, the owner's pair: 24 exits outside the two runs**

| % of the mix | whole mix | four funds | stocks | Treasuries | TIPS | credit | commodities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| average exit | −1.49 | −0.70 | −0.32 | −0.40 | −0.24 | −0.47 | −0.06 |
| exits that gained | 5 | 5 | 8 | 8 | 7 | 4 | 10 |
| cost a year | 2.76 | 1.31 | 0.60 | 0.75 | 0.44 | 0.86 | 0.11 |
| paid in 2008 | +14.05 | +14.23 | +0.93 | −2.10 | +4.25 | +9.97 | +1.00 |
| paid in 2020 | +7.77 | +5.31 | +1.88 | −2.85 | +1.45 | +3.86 | +3.43 |
| breaks even, years | 4.0 | 7.5 | 2.4 | never | 6.5 | 8.0 | 20 |
| all exits added | −13.9 | +2.6 | −4.9 | −14.6 | 0.0 | +2.6 | +3.0 |

**Five signs: 2 exits outside the two runs**

| % of the mix | whole mix | four funds | stocks | Treasuries | TIPS | credit | commodities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| average exit | −2.88 | −1.50 | −0.71 | −0.29 | −0.69 | −0.81 | −0.39 |
| exits that gained | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| cost a year | 0.45 | 0.23 | 0.11 | 0.04 | 0.11 | 0.12 | 0.06 |
| paid in 2008 | +13.01 | +8.59 | +2.14 | +0.53 | +4.35 | +4.25 | +1.75 |
| paid in 2020 | +5.82 | +2.65 | +1.39 | −0.20 | +0.10 | +2.54 | +1.98 |
| breaks even, years | 21 | 24 | 16 | 3.7 | 21 | 27 | 31 |
| all exits added | +13.1 | +8.2 | +2.1 | −0.2 | +3.1 | +5.2 | +3.0 |

**VIX alone, the rule of IDEA-089: 29 exits outside the two runs**

| % of the mix | whole mix | four funds | stocks | Treasuries | TIPS | credit | commodities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| average exit | −1.08 | −0.48 | −0.18 | −0.35 | −0.20 | −0.28 | −0.06 |
| exits that gained | 6 | 9 | 9 | 11 | 11 | 7 | 13 |
| cost a year | 2.42 | 1.08 | 0.41 | 0.79 | 0.46 | 0.62 | 0.14 |
| paid in 2008 | +10.45 | +8.64 | +1.50 | −1.13 | +4.31 | +4.33 | +1.43 |
| paid in 2020 | +11.05 | +6.31 | +2.93 | −3.55 | +1.06 | +5.25 | +5.36 |
| breaks even, years | 4.4 | 6.9 | 5.5 | never | 5.9 | 7.7 | 24 |
| all exits added | −9.8 | +1.0 | −0.8 | −15.0 | −0.5 | +1.5 | +5.0 |

- **No choice makes the ordinary alarms pay.** All 21 averages are negative, also at one time the measured cost.
- **Narrower is cheaper, mostly because Treasuries are not sold.** Selling only Treasuries on the pair's alarms loses
  14.6% over all exits, the two runs included, because Treasuries rose in both.
- **The four funds come out about even in hindsight.** With the pair they need one run every 7.5 years. We had two in
  13.6 years, one every 6.8, and knew both beforehand. All exits together add 2.6%, about 0.2% a year. On the recorded
  books the same choice makes −1.9% (plain core, from 2012) and 0.0% (trend book).
- **The five signs look best and say least.** They rang twice outside the two runs, wrongly both times, and I chose them
  knowing 2008 and 2020.
- **The table is not a menu.** A later test that fixes its scope because of it has picked one of seven and counts seven.
  Selling half instead of all halves every number and flips no sign. A hedge is another instrument; plan §8 leaves it out.

**Why these four funds.** Sizing at equal risk gives most money to what is calm. Before Lehman, EMB moved 3.6% a year and
SPY 20.3%, so the mix held 14 times as much EMB as SPY. Then EMB fell 34.2% and SPY 26.4%. The fair measure is the fall in
units of the fund's own yearly volatility before it began:

| first squeeze day to the low | LQD | HYG | EMB | TIP | SPY | EFA | EEM | IEF | GLD | USO |
|---|---|---|---|---|---|---|---|---|---|---|
| from 2 September 2008 | 2.0 | 3.6 | 9.5 | 1.4 | 1.3 | 1.7 | 1.4 | 0.1 | 0.3 | 1.0 |
| from 26 February 2020 | 3.9 | 3.4 | 6.9 | 2.3 | 1.7 | 2.0 | 1.4 | −0.1 | 0.9 | 2.1 |

| share of the mix's | stocks | Treasuries | TIPS | credit | commodities | four funds |
|---|---|---|---|---|---|---|
| ordinary risk | 15% | 15% | 23% | 27% | 20% | 49% |
| loss, autumn 2008 | 13% | −2% | 12% | 69% | 8% | 81% |
| loss, March 2020 | 15% | −2% | 17% | 52% | 18% | 70% |
| loss, November 2014 | 17% | −5% | 8% | 49% | 30% | 57% |
| loss, January 2018 | 33% | 8% | 16% | 29% | 14% | 45% |
| what it earned a year outside the two runs | 2.0% | 1.3% | 2.5% | 4.0% | 0.1% | 6.5% |

By the reading rule written before the numbers, the four funds as a group pass for the pair and for VIX alone. They carry
more of what the runs paid than their 49% of ordinary risk (101% and 68% for the pair), and they pay for themselves with
runs further apart than the whole mix (7.5 against 4.0 years). I had expected the second to come out close, and was wrong.
Fund by fund, only credit does the work: TIP fell about as far as stocks do for its volatility, and its large loss in
points comes from holding a whole sleeve alone. In the two short squeezes the four took about their usual share. Part of the
result is built in, because a squeeze day asks for a wider Baa spread.

### Why, in the data

**Case by case.** Every exit of the pair is in section 3, and the [page](report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html) draws each one day by day
(prices, what each class made or lost, the readings, the days every rule is out).

| the pair | the 3 timely exits | the 24 exits outside the two runs, median |
|---|---|---|
| under the 63-day high on the alarm day | 4.2%, 15.4%, 6.0% | 3.9% |
| fell further | 8.9%, 10.9%, 15.1% | 0.5% |
| sessions to the low | 12, 16, 14 | 2 |
| sessions out | 12, 23, 29 | 10 |
| rose by the buy-back | 0.0%, 3.1%, 8.3% | 1.7% |
| paid, after cost | +8.6%, +8.0%, +7.8% | −1.5% (average −1.49%) |

- **The fall is over when the alarm rings.** Seven of the 24 never fell further and 14 were at the low within two sessions.
  Added up, the 24 exits avoided 24.0%, gave up 49.1% of rebound and paid 10.6% of cost.
- **Coming back sooner is not enough.** Bought back at the exact low every time, which nobody can do, an exit would make
  0.56% on average and 13 of 24 would gain.
- **Waiting for confirmation fails too.** After the exit of 27 February 2020 the mix first rose 7.4% in five sessions, like
  one more false alarm. On session 14 it stood 15.1% lower.
- **Nothing tells them apart on the day.** The credit reading comes nearest (0.80, 1.00 and 0.96 at the timely exits), but
  three false alarms of VIX alone had 0.96 to 0.97. Gold and the yen both fell over the ten sessions before 1 of the 3
  timely exits and before 7 of the 24 others.
- **My reading, not tested: the signs measure fear, not who has to sell.** By the news of the day, 9 of the 24 came from
  European debt and politics, 7 from China, emerging markets and oil, 4 from US banks in 2008 and 2009, 4 from the Fed or
  crowded positions. Bad news is priced within a day or two. In 2008 and 2020 somebody had to sell for two to three weeks:
  margin calls and money funds in one, bond-fund redemptions and hedge funds in the other. The dollar helps little because
  it also rises when Europe is the one in trouble: the euro fell before 21 of the 24 alarms.

### What to add

Another threshold does not touch the cause. An improvement either does without an alarm or uses data that show the seller.

| rank | hypothesis | why it could work | what changes | chance to pass, rough | data |
|---|---|---|---|---|---|
| 1 | **Size credit and TIPS by their volatility in a run.** This is IDEA-090, already on file with a committed plan | the calmest funds get the most money and lose the most in a run; a smaller size works every day and needs no timing | the sizing formula, no signal | 5% to 8% | in the lake; its EDA has not been run |
| 2 | **The five signs predict the volatility of the whole book** over the next two weeks, and the book is scaled smoothly | the signs may not know the direction but may know that it will be rough | size moves by degrees, no exit | 3% to 6%. A bad omen: after IDEA-089's alarms volatility was 0.91 times the past quarter's, on other days 0.85 | in the lake |
| 3 | **An alarm that sees who has to sell:** large redemptions from bond funds, prices under net asset value | fear passes in two days, redemptions take weeks | one more condition on the alarm | no estimate; with two runs no alarm can pass the final test | daily fund shares and net asset values; the source I know of starts in April 2017 and covers one run |

- **Why sizing first.** It needs returns only, so it could be tried on the years before 2007, which hold other runs. The
  alarm needs VIX3M, which starts in December 2007. Going back needs older credit and emerging-market bond returns; the
  lake has none, and a download needs the owner's yes.
- **Both chances are under the line of 10%, so neither idea can go to a trial as it stands.** IDEA-090's own plan says 11%,
  because it expects an effect of 0.15 of a month's noise. I expect 0.05 to 0.10: our recorded volatility and VIX-curve
  gates on a stock book read 0.09 and 0.10, these four funds lost about their usual share in the two short squeezes, and the
  test leaves out both runs, where the effect would be largest. Its plan provides for this. The EDA can run; under 10% there is
  no trial, and using the rule is a design choice of the base book.
- **How I got them.** For IDEA-090: the 18 crisis months since 2009 that its plan uses, and two counted trials. If its scope
  were changed because of the table above, it would count eight trials and fall to about 2%, so its EDA should run exactly
  as planned. For the volatility forecast: an extra return of 0.10 of its own risk over 17 years and three to five trials.
  Counted with the trials of the earlier volatility-scaling idea (IDEA-057), 23 in all, it is 1% to 2%.
- **What it costs.** Outside the two runs credit earns the mix 4.0% a year and TIPS 2.5%, more than the other three
  sleeves together (3.4%). Holding less of them gives part of that up in every calm year. Whether that is right depends on
  the loss the base book may take.
- **What must be settled first:** whether the base book holds these funds. The design now waiting for its test (G127) has
  neither credit nor TIPS, and then the first hypothesis has nothing to act on.
- **For the training sandbox the owner opened the same evening** (logged, separate from this record), the table points to
  one thing first: do not sell Treasuries on an alarm, and move the money from credit into them rather than into cash.
  While the pair was out they earned the mix about 0.2% an exit outside the two runs, 1.8% in autumn 2008 and 2.7% in March
  2020. Observed, not tested, and yields fell through most of these years. A better way back has less room: 0.56% an exit
  at the very most outside the two runs.
- **Not worth another test:** the same alarms on credit only. That scope is picked from this table, and even in hindsight
  it only breaks even.

### Key evidence 1: too few squeezes

| question | number | compare with | what it means |
|---|---|---|---|
| How many squeezes were there? | **4** from 2008 to 2021, **3** from 2022, **1** from 1993 to 2007 | calm made-up markets give 3.8, 1.0 and 2.9 by accident | In the seen years the count is no higher than bad luck. |
| How many look like a run? | **2**: autumn 2008 (18 squeeze days) and March 2020 (9) | 70% of accidental squeezes have 1 or 2 days; 5% of 14-year histories contain one of 9 or more | The other two (November 2014, January 2018) look like bad fortnights. The two that accident hardly explains are those we already knew. |
| Would a final run tell skill from luck? | **0.08** for the pair, which must catch 3 of 3 | line 0.10 | No. |
| Can a tree model learn the pattern? | it finds a planted pattern in **12 of 100** made-up worlds | the plan's line was 50; where there is nothing to find it claims a pattern in 8 of 100 | No. The model stopped and look P7-3 was not run. A gate that was told the pattern finds it in 79, so the test was fair. |

![Squeezes counted in each period against what calm markets give by accident](figures/counts.png)

*Number of squeezes. Blue: counted. Grey: calm made-up markets with the correlations and tails of 2008 to 2021, average
and the middle 80% of 1,000 histories.*

### Key evidence 2: what every alarm paid

![What each exit paid on the mix, for the pair, the five signs and the VIX curve alone](figures/alarms.png)

*One dot per exit, 2008 to 2021: what stepping out of the mix gained or lost against staying in, after three times the
measured cost. Blue circle: in time. Orange diamond: late. Grey: false. Bands: the two runs known before the plan; dotted
lines: the two short squeezes.*

| 2008 to 2021 | owner's pair | five signs | VIX curve alone, for reference |
|---|---|---|---|
| alarms | 28 | 4 | 31 |
| in time / late / false | **3 / 1 / 24** | 2 / 0 / 2 | 2 / 1 / 28 |
| false alarms a year | **1.8** | 0.15 | 2.1 |
| squeezes caught in time, of all 4 | 2 | 2 | 2 |
| squeezes caught in time, of the 2 we did not know | **0** | 0 | 0 |
| sessions from the alarm to the lowest close | 34 and 17 in 2008, 0 in 2018, 14 in 2020 | 30 in 2008, 6 in 2020 | 31 in 2008, 3 in 2018, 15 in 2020 |
| **the mix at 10% volatility, after 3× cost** | | | |
| average exit outside the two known runs | **−1.49%**, 5 of 24 gained | −2.88%, 0 of 2 gained | −1.08%, 6 of 29 gained |
| cost a year outside the two known runs | **2.76%** | 0.45% | 2.42% |
| gained in a known run, average of the two | 10.9% | 9.4% | 10.7% |
| pays for itself with one run every | **4.0 years** | 21 years | 4.4 years |
| all exits added up, both runs included | **−13.9%** | +13.1% | −9.8% |
| **plain core, about 3% volatility, from 2012** | | | |
| cost a year, gained in March 2020, all exits added up | 0.70%, 1.7%, −5.0% | 0.15%, 1.3%, −0.1% | 0.59%, 2.8%, −2.8% |
| **trend book, about 3% volatility** | | | |
| cost a year, gained in a known run, all exits added up | 0.36%, 0.5%, −3.7% | 0.03%, 0.5%, +0.7% | 0.29%, 0.5%, −2.8% |

*How to read it:* a gate is insurance. What it costs in years without a run is the premium, what it saves in a run is the
payout, and 10.9% over 2.76% a year gives 4.0 years. At the measured cost itself the pair costs 2.2% a year and needs a
run every 5.1 years; all its exits together still lose 6.1%. The verdict does not hang on the cost.

**The five signs look good and are no evidence.** Two of their four alarms were right, and the same alarms on random dates
catch two squeezes in 1 of 80 cases. But I chose these signs knowing 2008 and 2020. Outside those two runs they rang
twice, wrongly both times, and stayed silent in the other two squeezes. On the plain core their exits add up to zero.

### What we learned

1. **Compare the scope before choosing it.** IDEA-089 took "these four funds" as given. The comparison shows that three of
   them had a reason and one had not, and that no scope saves these alarms.
2. **Count first.** Two real runs in fourteen years mean that no rule for them can be proved on our data, however good the
   rule is. This holds for the VIX curve, the pair, the five signs and the trees.
3. **Adding the dollar did not make a better gate.** With nothing else changed, a strong dollar takes the curve's alarms
   from 65 to 28 (what the 65 would have cost was not read; that would be another look). Against the rule of IDEA-089, which
   waits for two inverted closes, the pair rings about as often (28 against 31), catches the same two runs and costs about
   the same a year (2.8% against 2.4%).
4. **Even a timely exit keeps little when the run ends fast.** On 27 February 2020 the pair left one day after the squeeze
   began. The plain core then fell 8.8% and rose 7.7% before the pair came back on 8 April. The gate kept 1.8 points of
   the 8.8; on the trend book 0.3 of 5.2. The all-clear matters as much as the alarm.
5. **Sizing by everyday volatility gives most room to the funds that are calm until nobody wants them.** In March 2020 TIPS
   and credit were 46% of the recorded trend book and made 91% of its loss. This is a matter of the book's design and needs
   no alarm.
6. **A tree model is the wrong tool for a handful of events.** On random inputs it scores an AUC of 0.95 in sample and
   0.48 out of fold: with 30 squeeze days among 3,408 it can always fit something. With made-up squeezes it starts to find
   a strong pattern somewhere between 8 and 16 examples. We have 4.

### Other patterns seen (observed, not tested)

- **Leaving only commodities on an alarm costs almost nothing** (0.1% a year, 10 of 24 exits gained), the best-looking cell
  of the comparison. The reason is dull: commodities earned 0.1% a year, so there was nothing to miss.
- **The two short squeezes began in a calm market,** with the VIX at 12.2 and 11.6. A gate that waits for a frightened
  market comes late there by design. In 2018 the pair rang on the day of the low.
- **A rate shock is another problem.** When yields jump, the five signs read a little lower than on other days (0.44
  against 0.47) and no squeeze began there. The pair hardly overlaps with the real-yield gate of IDEA-092 (correlation
  0.06).
- **Twice, in 2008 and 2013, the mix lost as in a squeeze while the dollar fell.** A gate that asks for a strong dollar
  would miss these.
- **Asset managers added Treasury futures while they cut stocks** (+1.3 and −1.7 standard deviations). Futures show only
  part of the picture, because a fund can sell bonds and buy futures to keep its duration.

### What happens next

1. **The card** (section 8; the lead closed it on 2026-12-22). My recommendation was to close it: no scope and no action on the recorded alarms
   changes the result. The other choice is the five signs as a warning light. It would have rung four times in 13.6 years,
   needs the dollar index built from same-day exchange rates, which the lake does not hold, and a written rule for what to
   do when it rings. If nobody acts on a light it changes nothing; if somebody does, it is the gate measured here.
2. **No final run on 2022 to 2025 for these rules.** Its chance is under the line and a failed run would teach us nothing.
   The unseen years stay unseen for an idea that can use them.
3. **Next: the EDA of IDEA-090, exactly as its plan is written.** An earlier report of mine offered "size credit and TIPS by
   what they lose in a squeeze" as a new card. It is not new: IDEA-090 says it.

## 1. Economic logic

The card's chain: holders who must raise dollars (who) sell what has a bid (pressure), which shows within hours in
options and currencies and within days in the bond funds (trace), and all sleeves of the book lose for about two weeks
(returns).

- **Who: half right.** The four bond funds traded at 2.5 times their normal dollar volume in the ten sessions after the
  first squeeze day (1.15 on all days). Asset managers cut stock futures, but added Treasury futures in the median squeeze.
- **Pressure: supported.** The bonds that are harder to sell lost more than Treasuries of the same duration in all four
  squeezes: LQD 4.7%, HYG 5.2%, EMB 4.7%, TIP 1.6%. The last two are not built into the label. Trading the funds cost more
  in three of four (price impact 1.39 times at the median, under the 1.5 the plan expected).
- **Trace: the signs are separate** (mean rank correlation 0.22) **and their agreement is rare** (four alarms in 13.6
  years). Adding the dollar to the curve removes more than half of its alarms, and two a year are left.
- **Returns: refuted.** The mix did not earn less after an alarm. Outside the two known runs it earned about twice as much
  a day while the pair was out, and the 24 exits lost 1.49% each (standard error 0.34%).

**The thesis, corrected.** "Everything is sold for dollars" is too strong over two weeks. IEF rose over the first ten
sessions in three of the four squeezes. What fell together was everything that carries credit, inflation or growth risk.

## 2. Implications: results

> Which day: `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** older_years_usable (trace), who_funds_cut (who), dollar_as_traded (trace).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `coverage` | trace | The inputs cover the years the plan names, without gaps, and a signal sees a FRED value one day late | an input starts later than the plan says, or a row shows a FRED value of its own day | holds — a missing volume or range blanks only sign 4 of that fund | gates_judged_from 2008-06-06, first_days SPY 1993-02-01, IWM 2000-05-30, EFA 2001-08-28, EEM 2003-04-15, EWJ 1996-03-19, SHY 2002-07-31, IEF 2002-07-31, TLT 2002-07-31, TIP 2003-12-08, LQD 2002-07-31, HYG 2007-04-12, EMB 2007-12-20, GLD 2004-11-19, SLV 2006-05-01, USO 2006-04-11, DBA 2007-01-08, GSG 2006-07-24, VIXCLS 1993-01-04, VXVCLS 2007-12-04, DTWEXBGS 2006-01-02, DFF 1993-01-01, DTB3 1993-01-04, BAA10Y 1993-01-04, DFII10 2003-01-02, T10YIE 2003-01-02, DGS10 1993-01-04, WRESBAL 2002-12-18, SP500 1993-01-05, US5 1993-01-05, US10 1993-01-05, US20 1993-01-05, GOLD 1993-01-05, COPPER 1995-09-05, CRUDE_W 1993-01-05, DX 1993-01-05, seen_ret none, seen_open none, seen_high none, seen_low none, seen_volume EMB 1, unseen_ret none, unseen_open none, unseen_high none, unseen_low none, unseen_volume none, fred_longest_gap_days_seen 7, fred_longest_gap_days_unseen 7, rows_that_show_yesterdays_VIX 1, rows_equal_to_todays_VIX 0.0041 |
| `episode_counts` | returns | Squeezes are rare but there is more than one in the unseen years (plan §6: 5 to 12 seen, 1 to 4 unseen) | fewer than two in the unseen years: no final run on them can ever pass | undecided — from the unseen and the older years only these counts were read | D1_2008_2021 4, D1_days_2008_2021 30, D1_2022_2025 3, D1_1993_2007_older_label 1, D2_2008_2021 34, D2_2022_2025 12, sessions 3516 seen, 929 unseen, 3623 older |
| `more_than_bad_luck` | returns | There are more squeezes than calm markets with the same correlations and tails would show by accident | D1's count for 2008 to 2021 is at or below the mean of the simulated calm markets | undecided — correlations and tails of 2008 to 2021 were used for all three windows, because only counts may be read elsewhere | seen_counted_vs_by_accident 4 vs 3.8  (80% range 1 to 6), unseen_counted_vs_by_accident 3 vs 1.0  (80% range 0 to 2), older_counted_vs_by_accident 1 vs 2.9  (80% range 1 to 5), chance_of_at_least_the_seen_count 0.536, tail_dof 4.9 (older label 5.3) |
| `older_years_usable` | trace | The version of the five signs that can be built for 1993 to 2007 raises the same alarms as the full one | fewer than 70% of the alarms have one of the other version within ten sessions, in either direction | **refuted** — signals only, 2008 to 2021 | five_full_found_in_older 0.5, five_older_found_in_full 0.2, five_alarms_full_vs_older 4 vs 10, pair_full_found_in_older 0.5, pair_older_found_in_full 0.62, pair_alarms_full_vs_older 28 vs 21, rank_correlation_of_the_averages 0.88, squeezes_2008_2021_D1_vs_older_label 4 vs 3 |
| `power_measured` | returns | A single final run on years nobody has looked at can tell a gate that catches 40% of squeezes from luck | pass probability under 0.10 even with 1993 to 2007 added to 2022 to 2025 (stop 1 of the plan) | holds — averaged over the prior (40%, 20% to 60%); luck from alarms moved to random dates, the true overlap is not read | squeezes_2022_2025 3, squeezes_with_1993_2007 4, judged_for_the_luck_rate 4, luck_rate_pair 0.196, luck_rate_five 0.031, pass_2022_2025_planned 0.082, pass_with_older_planned 0.205, needed_planned 3 of 3; 3 of 4, pass_2022_2025_pair 0.082, pass_with_older_pair 0.041, needed_pair 3 of 3; 4 of 4, pass_2022_2025_five 0.36, pass_with_older_five 0.515, needed_five 2 of 3; 2 of 4 |
| `who_funds_cut` | who | Asset managers cut stocks and Treasuries in the same weeks | the median change of either is zero or above | **refuted** — two weeks from the last Tuesday report; net long over open interest | stocks_median_change_sd -1.68, stocks_each_squeeze_sd -2.2, -0.2, -1.1, -3.5, treasuries_median_change_sd 1.3, treasuries_each_squeeze_sd +2.1, +0.4, -0.7, +2.3 |
| `who_fund_volume` | who | The bond funds change hands far more than usual | median volume ratio at or below 1.1 | holds — every sale has a buyer: weak evidence of forced selling | median_ratio 2.47, each_squeeze 2.5, 1.7, 2.5, 3.5, median_all_days 1.15, share_of_all_days_above_the_median_squeeze 0.013 |
| `pressure_slow_bonds_fall_most` | pressure | Bonds that are harder to sell lose more than Treasuries of the same duration | at least three of the four funds lose more in at most half of the squeezes | holds — for LQD and HYG partly built into the label (the Baa spread widens) | share_of_squeezes 1, LQD_median_gap_pct -4.7, HYG_median_gap_pct -5.2, EMB_median_gap_pct -4.7, TIP_median_gap_pct -1.6, EMB_and_TIP_lose_more 4 and 4 of 4, IEF_ten_sessions_pct +1.6, +0.5, -1.4, +2.4 |
| `pressure_dealers_step_back` | pressure | Trading the funds costs more: more price move per dollar traded, wider ranges | price impact or the range-based spread is not above its level of the 63 sessions before | undecided | impact_median_ratio 1.39, impact_each 0.8, 1.5, 1.3, 2.6, range_spread_median_ratio 1.34, range_spread_each 0.9, 1.2, 1.5, 3.3 |
| `trace_separate_signs` | trace | The five readings are separate signs, not one sign measured five times | mean rank correlation between the readings at or above 0.8 | holds — signal only | mean_rank_correlation 0.22, highest protection and credit 0.35, share_of_sessions_average_at_0.80 0.0099, highest_average 0.93 |
| `trace_rare` | trace | Signs read together are rarely all high | the pair or the five signs raise more than four alarms a year or are out on more than 15% of sessions | undecided — signal only, 2008-06-06 to 2021-12-31 | vix 31 alarms, 2.3 a year, median 10 sessions, out 14.5% of sessions, pair 28 alarms, 2.1 a year, median 13 sessions, out 12.0% of sessions, five 4 alarms, 0.3 a year, median 14 sessions, out 2.1% of sessions |
| `trace_vix_alone` | trace | Most alarms of the VIX curve stand alone | the pair and the five signs are also on during at least 80% of them | undecided — signal only | vix_alarms 31, also_the_pair 0.65, also_the_five 0.06 |
| `fail_rate_shock` | failure:rates_rising | When yields jump nobody has to sell, so the readings stay low | reported, not judged | holds | average_reading_while_yields_jump 0.44, average_reading_otherwise 0.47, share_of_sessions_with_a_yield_jump 0.1, squeezes_that_begin_in_a_yield_jump 0 of 4 |
| `fail_rescue` | failure:qe_expanding | The central bank supplies the cash while the gate is still out | reported, not judged | undecided — signal only | pair_sessions_to_the_buy_back median 13, longest 47, pair_buy_backs_while_the_Fed_expands 0.5, five_sessions_to_the_buy_back median 14, longest 39, five_buy_backs_while_the_Fed_expands 0.75, share_of_sessions_the_Fed_expands 0.45 |
| `fail_from_calm` | failure:low_vol | Some squeezes start in a calm market, before any sign can rise | reported, not judged | undecided — label only | squeezes_that_begin_with_VIX_under_15 2 of 4, share_of_sessions_with_VIX_under_15 0.34 |
| `fail_dollar_falls` | failure:dollar falls | Falls of the same kind in which the dollar drops are fewer than the squeezes | reported, not judged | holds — label only | episodes_with_a_falling_dollar 2, squeezes 4, by_year 2008, 2013 |
| `label_is_the_book` | returns | The mix loses when the base book loses | daily correlation with the plain core below 0.70 (the work stops and goes to the lead) | holds — the plain core has saved weights only from February 2012 (the plan said 2004) | core_daily 0.88, core_ten_sessions 0.9, core_from 2012-03-01, trend_daily 0.7, trend_ten_sessions 0.75, trend_from 2008-01-02, mix_volatility_pct 11.2 |
| `dollar_as_traded` | trace | A live gate can see the dollar in time: the index follows currencies that trade all day | rank correlation with the futures below 0.9, or more than one alarm in ten changes with the Fed's release days | **refuted** — futures from 2010-06-07; six currencies at equal weight | rank_correlation_with_currency_futures 0.879, pair_alarms_lost_or_moved 9 of 28, pair_alarms_by_release_days 25, five_alarms_lost_or_moved 2 of 4, five_alarms_by_release_days 2 |
| `cost_per_round_trip` | returns | Stepping out of the whole book and back costs little against a squeeze of 4% or more | reported, not judged | holds — bp of the book; median over the alarms | cost_table etf_screen_costs_20261207.csv, one_way_bp 2.0 to 5.8, mix_pair_bp_1x 13.5, mix_pair_bp_3x 40.4, core_pair_bp_1x 3.7, core_pair_bp_3x 11, trend_pair_bp_1x 1.5, trend_pair_bp_3x 4.5, mix_pair_yearly_bp_3x 85.7, mix_five_bp_1x 11.2, mix_five_bp_3x 33.5, core_five_bp_1x 3.8, core_five_bp_3x 11.3, trend_five_bp_1x 1, trend_five_bp_3x 3, mix_five_yearly_bp_3x 9.7, gross_of_the_mix 3.6 |
<!-- eda-checks:end -->

**Read with care.**
- `power_measured` reads *holds* by its formula, because the five signs reach 0.36. That number is too kind: the gate
  fired four times in 13.6 years, so about 1.1 alarms are expected in the unseen 3.75 years and it needs two hits. If
  every alarm were right the chance is 0.30, if half were, 0.11 (post hoc, Poisson).
- The five signs rang once in 2008 and once in 2020. That looks accurate, but I knew both runs when I chose the signs, so
  the plan leaves them out of the evidence. They raised no alarm in 2014 or 2018, so they missed both other squeezes. That
  alone makes P7-2 read *refuted* by the plan's words, whatever the returns say. I said so before the look was run
  (03543e24); it was run for the record of its alarms, which is in key evidence 2.
- The first version of `trace_vix_alone` made the dollar look useless (31 alarms against 28). The two rules differ in more
  than the dollar: mine acts on one close, IDEA-089's on two. Panel P8 changes one thing at a time.

## 3. Standard panels

**P1 signal and input audit.** All eleven indicators and five readings exist on all 3,418 sessions from 2008-06-06 to
2021-12-31, without a gap. They move at very different speeds: the correlation of a reading with itself 21 sessions later
runs from −0.10 (credit funds) to 0.34 (VIX curve). The [page](report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html) draws every reading on a daily calendar
axis. Share of sessions out and number of alarms by year:

| | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| VIX curve alone: out, % | 63 | 20 | 15 | 25 | 0 | 4 | 11 | 11 | 9 | 2 | 32 | 11 | 22 | 0 |
| VIX curve alone: alarms | 2 | 2 | 3 | 4 | 0 | 1 | 3 | 4 | 3 | 1 | 4 | 2 | 2 | 0 |
| the owner's pair: out, % | 47 | 14 | 17 | 20 | 0 | 9 | 10 | 11 | 7 | 0 | 26 | 10 | 12 | 0 |
| the owner's pair: alarms | 4 | 4 | 4 | 2 | 0 | 2 | 3 | 3 | 2 | 0 | 2 | 1 | 1 | 0 |
| five signs: out, % | 27 | 0 | 0 | 0 | 0 | 4 | 0 | 2 | 0 | 0 | 0 | 0 | 7 | 0 |
| five signs: alarms | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 0 |

2008 starts on 6 June.

![The average of the five signs, 2008 to 2021, with the days its gate is out](figures/signs.png)

*Average reading of the five signs: the share of earlier days that were calmer. Blue bands: the four alarms. Signal only.*

**P4 events, regimes and change over time.** The four squeezes. Losses run from the close of the first squeeze day to the
lowest close, with the mix held and not resized. Event names are my attribution.

| first squeeze day | event | squeeze days | lowest close | mix | stocks | Treasuries | TIPS | credit | commodities | dollar | Baa spread | plain core | trend book |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2008-09-02 | Lehman and after | 18 | 2008-10-28 | −48.2% | −6.2% | +0.8% | −5.8% | −33.3% | −3.7% | +12.0% | +2.26 |  | −1.0% |
| 2014-11-26 | OPEC keeps pumping | 1 | 2014-12-11 | −4.6% | −0.8% | +0.2% | −0.4% | −2.3% | −1.4% | +2.2% | +0.06 | −0.8% | −0.3% |
| 2018-01-26 | Short-volatility funds collapse | 2 | 2018-02-09 | −11.4% | −3.8% | −1.0% | −1.8% | −3.3% | −1.6% | +1.5% | +0.07 | −2.1% | −2.4% |
| 2020-02-26 | COVID, dash for cash | 9 | 2020-03-18 | −49.1% | −7.1% | +1.2% | −8.5% | −25.7% | −8.9% | +5.6% | +1.61 | −9.7% | −5.8% |

The mix is a yardstick, not a book: it needs 3 to 5.4 times gross to reach 10% volatility. The recorded books hold 1.0
times gross at about 3% volatility. Their losses are over cash. The trend book's come from its run's integer-share replay,
as in the curves below; the plain core has only the test's vectorized returns, and its weights start in 2012.

*What the recorded trend book lost, by sleeve* (post hoc, % of the book, from the event-study tool; it splits the run's
vectorized return, which is up to 0.3 points away from the replay above):

| first squeeze day | stocks | Treasuries | TIPS | credit | commodities | cash, costs | book | largest | TIPS and credit held |
|---|---|---|---|---|---|---|---|---|---|
| 2008-09-02 | −0.06 | +0.38 | −0.44 | −0.68 | −0.05 | −0.11 | −0.95 | EMB −0.55, TIP −0.44 | 24% |
| 2014-11-26 | −0.07 | +0.09 | 0.00 | −0.32 | 0.00 | −0.01 | −0.31 | EMB −0.25 | 18% |
| 2018-01-26 | −1.64 | −0.01 | −0.05 | −0.36 | −0.39 | −0.01 | −2.45 | SPY −0.44, EFA −0.41 | 34% |
| 2020-02-26 | −0.40 | +0.17 | −2.11 | −3.40 | −0.36 | +0.02 | −6.07 | TIP −2.11, EMB −1.63, LQD −1.37 | 46% |

On all days of 2008 to 2021 the five sleeves move the mix by 3.5% to 4.1% a year each (credit 4.1%).

*The trend gate kept the quiet funds, and the book trades once a month.* At the decision of 28 February 2020 the gate let
stocks through at 0 to 0.16 of full size, HYG at 0.28 and EMB at 0.60, but TIP at 0.93 and LQD at 0.92, because both were
still rising. So the book went into March with 0.5% in stocks and 31.8% in TIP and LQD. Their gates fell under one half on
11 March, when the funds were 7.0% and 7.8% below their top of 6 March. The next rebalance came on 1 April, so the book
held both through the low of 18 March (−11.2% and −17.7%). Whether trading more often would pay over all years is not
tested here.

*The deepest falls of the recorded trend book to 2021* (replay, total return). The first is a squeeze: −7.0%, 6 to 18 March
2020. The next two are not: −2.7%, May to June 2006, and −2.6%, May 2013 to March 2016, a slow fall in which the squeeze of
2014 took 0.3 points. A gate on squeezes works on the deepest fall and leaves the other two.

Both come from `data/panels.json` (`trend_gates_march_2020`, `trend_book_deepest_falls`). The whole window, with prices,
positions and the loss by holding: `python -m alpha_research.backtests.reporting.event_study d8cba4eb --start 2020-02-18 --end
2020-03-31 --out data/event_studies/d8cba4eb` (the other three squeezes: change the dates).

*Every exit of the pair.* The date is the close at which it rang; the news is my attribution. *Days out* and *low after* are
sessions. *Below high* is how far the mix stood under its 63-day high that day, *fell* the further fall, *rose* the rise from
the low to the buy-back, all in percent. The last two columns are what the exit paid after three times the cost, in percent
of the whole mix, when everything is sold and when only the four funds are. There are two groups of 24:
24 alarms are false, 23 of them outside the two known runs and one, of 13 November 2008, inside autumn 2008; 24 exits lie
outside the two runs, those 23 and the late one of 9 February 2018. The averages above are over the second group. The gate
is out for 13 sessions at the median of all 28 exits and for 10 at the median of those 24.

| alarm | news | kind | days out | below high | fell | low after | rose | whole mix | four funds |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2008-08-01 | Fannie Mae and Freddie Mac | false | 16 | 6.4 | 1.3 | 7 | 0.6 | +0.3 | −0.6 |
| 2008-09-10 | five days before Lehman | **in time** | 12 | 4.2 | 8.9 | 12 | 0.0 | +8.6 | +9.9 |
| 2008-10-03 | rescue bill passed, markets still falling | **in time** | 23 | 15.4 | 10.9 | 16 | 3.1 | +8.0 | +4.9 |
| 2008-11-13 | Citigroup in trouble | false | 17 | 21.9 | 0.9 | 5 | 3.3 | −2.5 | −0.6 |
| 2009-01-21 | fear of bank nationalisation, UK and US | false | 6 | 2.6 | 0.7 | 1 | 1.0 | −0.5 | −0.5 |
| 2009-02-03 | fear of bank nationalisation | false | 4 | 3.1 | 0.3 | 2 | 1.0 | −0.9 | −0.4 |
| 2009-02-18 | US stocks on the way to the March low | false | 18 | 3.7 | 3.7 | 13 | 2.4 | +1.2 | +1.2 |
| 2009-10-29 | a setback after six months of recovery | false | 8 | 2.4 | 0.2 | 2 | 3.1 | −3.2 | −1.7 |
| 2010-01-26 | Volcker rule, China tightens, Greece | false | 14 | 2.2 | 3.3 | 11 | 1.9 | +1.1 | +1.4 |
| 2010-04-28 | Greece cut to junk | false | 2 | 0.8 | 0.0 | 0 | 1.3 | −1.7 | −1.0 |
| 2010-05-07 | the day after the flash crash | false | 24 | 4.0 | 2.3 | 11 | 2.0 | −0.1 | −0.4 |
| 2010-11-29 | Ireland asks for help | false | 3 | 5.5 | 0.2 | 2 | 0.8 | −0.9 | +0.1 |
| 2011-06-17 | second rescue of Greece | false | 4 | 2.8 | 0.0 | 0 | 1.5 | −2.1 | −1.4 |
| 2011-08-05 | US downgrade, euro crisis | false | 46 | 3.9 | 0.2 | 40 | 1.3 | −1.4 | −0.8 |
| 2013-02-26 | Italian election | false | 9 | 3.9 | 1.7 | 7 | 0.7 | −0.1 | +0.9 |
| 2013-06-21 | the Fed plans to buy fewer bonds | false | 14 | 18.7 | 0.0 | 0 | 5.4 | −5.8 | −2.8 |
| 2014-01-28 | emerging-market currencies fall | false | 11 | 1.9 | 0.0 | 0 | 2.1 | −2.7 | −0.7 |
| 2014-08-01 | Argentina defaults, high-yield outflows | false | 9 | 4.3 | 0.4 | 1 | 2.4 | −2.6 | −2.0 |
| 2014-12-15 | oil and the rouble collapse | false | 6 | 7.4 | 0.0 | 0 | 1.2 | −1.6 | −1.5 |
| 2015-01-15 | Swiss franc floor removed | false | 5 | 2.3 | 0.0 | 0 | 0.8 | −1.3 | −0.6 |
| 2015-07-09 | Greek referendum, Chinese stocks fall | false | 6 | 5.2 | 0.6 | 6 | 0.0 | +0.2 | −0.1 |
| 2015-08-27 | after the yuan devaluation | false | 16 | 8.4 | 1.2 | 12 | 0.7 | 0.0 | +0.1 |
| 2016-01-08 | Chinese trading halts, oil falls | false | 15 | 8.3 | 2.2 | 7 | 3.9 | −2.1 | −0.6 |
| 2016-06-27 | Brexit vote | false | 3 | 0.9 | 0.0 | 0 | 4.0 | −4.4 | −2.7 |
| 2018-02-09 | short-volatility funds collapse | late | 20 | 9.9 | 0.7 | 2 | 2.4 | −2.3 | −0.7 |
| 2018-10-26 | sell-off of the fourth quarter of 2018 | false | 47 | 10.2 | 4.3 | 21 | 6.3 | −2.2 | −1.1 |
| 2019-08-06 | US tariffs, the yuan passes 7 | false | 23 | 0.0 | 0.7 | 1 | 2.9 | −2.6 | −0.8 |
| 2020-02-27 | COVID, dash for cash | **in time** | 29 | 6.0 | 15.1 | 14 | 8.3 | +7.8 | +5.3 |

The same list for the five signs and for VIX alone is on the [page](report/2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html) and in
[scopes.json](data/scopes.json).

**P8 redundancy.** States only, no return.

| gate | other state | other is on | other on while the gate is out | gate out while the other is on | correlation |
|---|---|---|---|---|---|
| the owner's pair | VIX curve alone (IDEA-089) | 14% | 72% | 59% | 0.60 |
| the owner's pair | VIX above 30 | 11% | 43% | 46% | 0.37 |
| the owner's pair | vol_spike | 8% | 42% | 62% | 0.46 |
| the owner's pair | real-yield gate (IDEA-092) | 18% | 24% | 16% | 0.06 |
| the owner's pair | more than half of the trend gates shut | 24% | 60% | 30% | 0.31 |
| five signs | VIX curve alone (IDEA-089) | 14% | 79% | 12% | 0.27 |
| five signs | VIX above 30 | 11% | 79% | 15% | 0.32 |
| five signs | vol_spike | 8% | 71% | 19% | 0.34 |
| five signs | real-yield gate (IDEA-092) | 18% | 69% | 8% | 0.20 |
| five signs | more than half of the trend gates shut | 24% | 100% | 9% | 0.26 |
| the owner's pair | five signs | 2% | 15% | 83% | 0.32 |

*What the dollar adds, one change at a time* (post hoc, signals only; both columns use the pair's buy-back):

| | VIX curve alone | and a strong dollar | change | sessions out |
|---|---|---|---|---|
| one inverted close is enough | 65 alarms | 28 alarms | −57% | 19.7% to 12.0% |
| two inverted closes in a row | 40 alarms | 17 alarms | −57% | 14.3% to 8.5% |

The dollar is in its top fifth on 41% of the days the curve is inverted and on 20% of other days.

### Baseline: what the gate would protect

The gate's own curve comes with a recorded test; none was run. This is the recorded book it would act on.

![Plain core, trend book, 60/40 and SPY at 10% volatility: growth of 1 and fall from the peak](figures/vol10.png)

*Growth of 1 on a log scale above, the fall from the last peak below, 2012-03 to 2021-12. Each line is cash plus a fixed
multiple of its return over cash. Backtest, not holdings, not advice.*

| 2012-03 to 2021-12 | Sharpe | max drawdown as recorded | at 10% volatility: multiple, over cash a year, max drawdown, Calmar | at 10% max drawdown: multiple, over cash a year |
|---|---|---|---|---|
| Plain core | 0.52 | −10.5% | ×3.22, 5.2%, −30.7%, 0.18 | ×0.95, 1.5% |
| Trend book | 0.47 | −7.0% | ×4.43, 4.7%, −28.2%, 0.18 | ×1.44, 1.5% |
| 60/40 | 1.11 | −18.9% | ×1.12, 11.1%, −20.9%, 0.57 | ×0.51, 5.1% |
| SPY | 0.95 | −33.7% | ×0.62, 9.5%, −21.8%, 0.46 | ×0.27, 4.2% |

The multiples are set after the fact to compare the lines. They are not a sizing rule: at 10% volatility the recorded
books need more than three times their size, against the 200% a standard margin account allows in ETFs. The page has the
same chart since 2005 without the plain core, and on the 10% drawdown scale.

**A known fault of the recorded trend book** (goal G126): it skipped 18 of its 235 monthly rebalances between August 2006
and May 2012. The four squeezes are not touched. The months March to May 2012 in the table above are, and so are 2.2 of
the 6.0 points the book made in SPY's fall of 2007 to 2009 (on the page). Its worst stretches were reviewed one by one in
goal G114.

## 4. Failure conditions

| condition (thesis) | proxy | what the data shows |
|---|---|---|
| Yields jump and nobody has to sell | `rates_rising` | Confirmed, and worse than expected. The average reading is 0.44 there and 0.47 elsewhere, and no squeeze began in such a spell. In 2013 both gates stayed in while the mix fell 19% and rang one session before the lowest close. The gate will not protect against a 2013 or a 2022. |
| The central bank ends the run while the gate is out | `qe_expanding` | The pair returns after 13 sessions at the median and 47 at the longest, the five signs after 14 and 39. Half of the pair's buy-backs came while the Fed was expanding (45% of all sessions). Confirmed in March 2020: after the pair left, the plain core fell 8.8% and then rose 7.7% before it came back, so 1.8 points were kept. On the trend book it was 0.3 of 5.2. |
| A squeeze starts in a calm market | `low_vol` | Confirmed. Two of four began with the VIX under 15, and no gate left those two in time. |
| The shock starts in the US and the dollar falls | none in the repo; the sign of the dollar itself | Two episodes of this kind, 2008 and 2013. The gate would stay in. |

**One more, found here: the dollar index is late.** The Fed publishes each week's daily values on the next Monday. Read on
those days, 9 of the pair's 28 alarms vanish or move by more than five sessions, and 2 of the five signs' 4. Six CME
currency futures follow the index with a rank correlation of 0.879, under the 0.9 of the plan. A live gate would have to
compute the index from daily rates of all its currencies, which the lake does not hold.

## 5. Spec choices

None proposed. A spec needs a gate that *holds* and a pass probability of 0.10 (plan §6). The pair and the five signs read
*refuted*, the pair's probability is 0.08, and the tree model failed its controls. Facts for anyone who builds such a gate
later:

- **Cost of one round trip of the whole book:** 13.5 bp for the mix at measured costs and 40 bp at three times that; 3.7 and
  11 bp for the plain core, which holds 1.0 times gross.
- **Two closes instead of one** also cuts alarms: 65 to 40 for the curve alone, against 65 to 28 with the dollar.

## 6. Prior and power

- **Prior, written before any count:** a gate catches 40% of squeezes in time (range 20% to 60%).
- **Luck, measured:** the pair is out 12% of sessions, and its alarms on random dates catch a squeeze 20% of the time. The
  five signs are out 2.1% and catch 3%.
- **Final run on 2022 to 2025, three squeezes:** 0.08 for the pair (3 of 3 needed), 0.36 for the five signs by the formula
  and 0.11 to 0.30 once the number of its alarms is counted in.
- **With 1993 to 2007 added:** one more squeeze, and the older version of the five signs finds only 50% of the full
  version's alarms (the plan asked for 70%). These years cannot be used.
- **What would raise it:** five squeezes in the test years take the pair to 0.12 and eleven to 0.30. At the rate of the seen
  years that is 17 and 38 years.

![Chance that a final run passes, by the number of squeezes it can be judged on](figures/power.png)

*Averaged over the prior. One-sided test at 0.067 divided by four (three looks and the run). The lines zigzag because
squeezes come in whole numbers.*

## 7. Predictive looks

Predictive looks: 2

Run once each on the lead's word of 2026-12-13: "跑，两个都看（P7-1 主人的组合，P7-2 五个信号），只读到 2021-12-31，
各记一行账，不是试验" (run both, read to 2021-12-31 only, one ledger row each, not a trial).
P7-3 (the tree model) was not run: the model failed its planted test ([controls.md](controls.md)).

The question of both: does the mix earn less over cash on the sessions the gate is out than on those it is in? The slope is
a day in minus a day out, so a useful gate has a positive one. The two known runs are left out of every reading; the
column with them is for information only.

| look | slope, bp a day | $t$ | one-sided $p$ | adjusted $p$ in `defensive_vol` | sessions | ledger row | with the two known runs |
|---|---|---|---|---|---|---|---|
| P7-1, the owner's pair | −4.1 | −1.08 | 0.86 | 0.86 (8 specs) | 3,261, out on 329 | 57 | +2.6, $t$ 0.51 |
| P7-2, the five signs | −28.5 | −1.48 | 0.93 | 0.93 (9 specs) | 3,261, out on 15 | 58 | +24.1, $t$ 1.42 |

| reading (plan §4) | the owner's pair | the five signs |
|---|---|---|
| 1. recorded statistic: $p$ ≤ 0.10? | no, the slope is negative | no, the slope is negative |
| 2. squeezes caught in time against random dates | 0 of 2, random dates catch 0.32 | 0 of 2, random dates catch 0.06 |
| 3. average payoff after 3× cost above zero? | −1.49% | −2.88% |
| **word** | **refuted** | **refuted** |

Reading 2 alone would settle nothing. A gate that catches 40% of squeezes shows 0 of 2 in 36% of cases. The pair is
refuted by readings 1 and 3. For the five signs all three rest on two alarms and 15 sessions.

**The scope comparison adds no ledger row.** It cuts payoffs that rows 57 and 58 already hold, and those of their
reference rule, by asset; the parts add up to the recorded payoffs. It gives no $t$, no $p$ and no verdict on a part. The
plan could not hold it as the third look either: that place belongs to the tree model, and the plan may not change after
the first data run. The price comes later: a spec that fixes its scope because of the table counts all seven choices. This
was written in [liq_scopes.py](liq_scopes.py) and committed before any of its numbers was read (7a76a5a1).

*Intuition:* $t$ measures how far the gap between days out and days in stands from zero, in units of its own noise. At
−1.08 the sign is wrong and the size is ordinary noise.

## 8. Conclusion

Recommendation: close
Reason: The signs do rise together in a run (both gates left in autumn 2008 and March 2020), but the return link fails: outside those two known runs the pair's 24 exits lost 1.49% each after cost, the mix earned 7.7 bp a day while it was out against 3.6 while it was in, neither gate caught either of the other two squeezes, so both read refuted and the plan's rule gives close; no other choice of what to protect changes the sign (21 of 21 averages outside the two runs are negative); and 4 squeezes in the seen years and 3 in the unseen ones are too few to prove any gate (pass probability 0.08, line 0.10).
Lead decision: close (lead, 2026-12-22). The gate rings mostly when nothing is running: 24 of the pair's 28 alarms were false, an exit outside the two known runs lost 1.49% after cost, and both looks had the wrong sign for a gate (t −1.08, −1.48). The abolished pass-chance line is not a reason here. Kept as an input: LQD, HYG and EMB carry most of the mix's loss in a run, so they are the first to cut if a better alarm is found.
Concluded: 2026-12-13

**The other choice, a warning light.** By the plan's rule it would need a gate that is neither refuted nor provable, and
there is none. The case for it: the five signs rang only four times, twice in a real run, and one run in 21 years would pay
for them on the mix. The case against it: I chose them knowing both runs, they have no hit outside them, and on the plain
core their exits add up to zero.

**What would change this.** Time: with five squeezes to judge on, the pair's chance rises to 0.12, and at the rate of the
seen years that takes 17 years. A gate whose all-clear comes within days of the central bank's action would be another idea
with its own card. Another threshold on the same signs is not a new idea and is not to be tried.

## 9. Departures from the plan

- **Dates.** The plan says the plain core has saved weights from 2004. They start on 2012-02-29, so its correlation with
  the mix (0.88 a day, 0.90 over ten sessions) is measured from 2012-03-01.
- **Time stamp.** The plan says its last change was made at 15:30 SGT. The commit is from 15:15, before the first data was
  read at 15:23.
- **Fewer squeezes than guessed.** The plan expected 5 to 12 in the seen years. There are 4.
- **Calm markets** for 1993 to 2007 and 2022 to 2025 use the correlations and tails of 2008 to 2021, because only counts may
  be read in those years.
- **Choices the plan left open for the tree model,** fixed in [liq_model.py](liq_model.py) and committed before the run:
  block ends on 1 June of even years, AUC read inside each block, made-up squeezes at least 64 sessions apart with the
  shapes of the real ones, 500 shifts per world, and inputs rounded to a grid of 0.01.
- **The planted test came out slightly harder than planned:** 53% of the planted squeezes began on a day with both signs
  high, not 60%. At 60% the trees still reach only 23 of 100 ([controls.md](controls.md)).
- **The two tables by year were joined once.** The plan keeps squeezes and alarms apart until step 4. I counted how many
  alarms fall in calendar years without a squeeze (18 of 28). That uses no day and no return, but it already tells part of
  the answer. The three gates had no free choice left by then.
- **Added after the first results,** all descriptive: how long accidental squeezes last, the dollar's effect with one change
  at a time, what the recorded books lost in the four squeezes and in which sleeves, the five signs' chance with few alarms, and the planted
  test with more squeezes and with a gate that was told the pattern.
- **Step 4's code grew before it ran** (36f0017f): one row per alarm, the mix's days out against its days in, and the rule
  of plan §6 in code. The plan does not say on which squeezes the "best gate" is chosen. I took those outside the two
  known runs; the rule then names the five signs (0 and 0 caught, fewer false alarms). Nothing depends on it, because
  every gate is refuted.
- **Added after the looks:** what each timely exit kept (`python liq_looks.py split`). It splits payoffs already read and
  reads no new day.
- **Added in the evening, at the owner's request:** the recorded exits split by what is protected, what each fund lost in
  the four squeezes, the review of every exit, and what the dollar, the euro, the yen, gold, Treasuries and stocks did in
  the ten sessions before each alarm. The method, the ledger decision and the reading rule of the split were committed
  before its numbers; the rest was added after seeing them and is description only. No rule, no threshold and no day after
  2021-12-31 was added, and the training years were not used to fit anything.
- **The split was checked twice:** every exit against the saved record (largest difference 2e-8), the parts against the
  whole (1e-9), and all of it by a separate calculation (5e-9).
- **The four pictures in this file** come from the first, English version of the page (216f0e0a). Their numbers are
  unchanged. The page itself is now in Chinese, for the owner.
- **The looks were recomputed by a second path:** percentiles by brute force, prices from adjusted opens, one explicit loop
  per exit, and statsmodels for the two $t$ values. All 32 payoffs and both statistics agree (largest difference 5e-9).
