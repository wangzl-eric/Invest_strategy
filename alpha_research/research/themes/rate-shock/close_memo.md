<!-- 2026-12-13: created by researcher event-flows (goal G119, level final). -->
# Close memo (结题书) — theme rate-shock

*Researcher event-flows, goal G119, 2026-12-13. The lead opened the theme on 2026-12-12 for the base book's second way to
fail, a jump in interest rates (2013, 2018, 2021, 2022, 2023), and for its flat years 2014 to 2016. The first way, a rush for
cash, is theme stress-gate. One card: IDEA-092, closed by the lead on 2026-12-13, no trial (DX54). For the owner, in Chinese:
[share_report.md](share_report.md). Check: `python -m alpha_research.lead deliverable --theme rate-shock --level final`.*

**In one paragraph.** When the 10-year real yield jumps, the base book's Treasuries, inflation-linked bonds and credit fall
together. Without its trend gate (the *plain book* below) it lost in 16 of 17 such jumps since 2012. The theme's card asked
whether the book can step out once a jump is under way. It cannot. From 2012 to 2021 the rule paid on 4 of 26 alarms and cost
0.41% of the book each time on average. The same rule had paid from 1963 to 1989, when the Fed followed every second alarm with
higher short rates. Since 2012 it followed one in six, and nothing at the alarm told which. Meanwhile holding bonds began to
pay, so every day out costs. **The book cannot time its way out of a rate shock. It can only hold fewer bonds, counted as one
group.** That is the next idea, and it has not been tested.

| what | kind | made on | data to |
|---|---|---|---|
| [Episode review](../../../../knowledge/studies/2026-12-13_rate_shock_episodes/README.md) of the two books | re-read of recorded runs of 2026-11-04 and 2026-11-05, no new backtest | 2026-12-13 | 2025-03-25 |
| [EDA of IDEA-092](../../../../knowledge/studies/2026-12-13_eda_real_yield_gate/eda.md): chain checks and panels | new analysis | 2026-12-13 | 2025-09-30 |
| Two counted looks, signal ledger rows 55 and 56 | new analysis, each run once | 2026-12-13 | 2002-12-30 and 2021-12-31 |
| [Failure review](../../../../knowledge/studies/2026-12-13_eda_real_yield_gate/eda.md#9-failure-review) | the two looks' returns cut again on the same alarms, no new look | 2026-12-13, evening | 2021-12-31 |
| Five [sandbox runs](../../../../knowledge/studies/2026-12-13_eda_real_yield_gate/sandbox_log.jsonl) | new runs on training data on the lead's word (DX136), each made once and logged; no look, no trial | 2026-12-13, 21:38 | 2021-12-31 |
| The idea's own return curve | not run: no recorded test | not run | not run |

**Ruled out for the base book:** selling after the real yield has jumped. Eleven versions were read and all lost: the rule; only
Treasuries, only TIPS, only credit, half of the bonds, or IEF short against them; the whole book; the ordinary yield as the
signal; windows of 10 and 42 sessions; a fixed month out.

**Not ruled out, because not tested:** one risk budget for all bonds at all times; the same alarm only when the yield curve is
flat, in other countries; another threshold.

**Left for the base book:** no gate on rates. The rebuilt book's trend sleeve already holds most of the idea: on 87% of the
days the rule is out, IEF has trailed cash over the past month.

## Question and thesis

Can the base book leave its bonds once a jump of the real yield is under way, early enough and for long enough to gain?

- **Thesis.** Many holders sell after the price has moved: bond funds after their investors have seen the loss, mortgage
  investors after their loans have lengthened, funds with a volatility target after volatility has risen. Their selling takes
  weeks, so a jump that has begun goes on.
- **What it would earn.** A mispricing: bonds too dear for as long as the late sellers are not done.
- **When it would fail.** The rise reverses within weeks (`rates_falling`), a dash for cash that the Fed ends (`vol_spike`),
  the Fed buys bonds (`qe_expanding`), a slow rise announced in advance (`hiking_cycle`).
- **The rule.** Out of the seven bond funds (SHY, IEF, TLT, TIP, LQD, HYG, EMB) when the 10-year real yield has risen over 21
  sessions by more than a normal month's move, $\sigma_t \sqrt{21}$; back in when it is no higher than 21 sessions before.

*Intuition:* a yield that only wobbles covers about 0.21 points in a month. The alarm says that this month rose by more. The
bet is that the rise is not over.

## Cards

| card | goal | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-092 | G119 (card and EDA) | FRED yields, the recorded books' saved weights and prices, CFTC futures positions | close | close (lead, 2026-12-13), no trial | in the book's own years 4 of 26 trips paid, −0.41% of the book on average ($t$ −1.98); the gain of 1963 to 2002 comes from alarms before 1990 |

## What the data said

- **The book holds about two bets, not five.** The 10-year real yield explains 53% of the plain book's daily moves. Three of
  its five sleeves are bonds and hold 72% of the money. TIPS are the largest position on the real yield, not the hedge
  against inflation that their name promises.
- **Who: not seen.** Eight weeks after an alarm, asset managers and leveraged funds together held more Treasury futures, not
  fewer (+0.26 standard deviations).
- **Pressure: not seen.** Bond volatility after an alarm is 1.01 times what it was before the rise.
- **Trace: half true.** The alarm saw 22 of 29 jumps, with 42% of the rise gone at the median. But the rise then goes on for no
  longer than that of a yield with no memory.
- **Returns: true before 1990, false since.** 1963 to 2002, 10-year Treasury at 10% volatility: +1.11% a trip, $t$ 3.78 for the
  recorded test, all of it from alarms before 1990. 2012 to 2021, the plain book's bond funds: −0.41% of the book, $t$ −1.98.
- **2014 to 2016 was the design, not a fault.** US stocks and long Treasuries paid best, commodities and most foreign stocks
  lost, and the book is built not to lean on one asset.

## Failure review

The core of this memo. All trips, tables and charts are in [section 9 of the
EDA](../../../../knowledge/studies/2026-12-13_eda_real_yield_gate/eda.md#9-failure-review). It reads returns that the two looks
and the episode review had read, plus five sandbox runs on the training period (DX136), marked below.

### Where it failed

At the link "the rise goes on". In the 21 sessions after an alarm the 10-year yield rose by another 0.43 of a normal month's
move in 1963 to 1989, against 0.19 after any day. From 1990 to 2002 it went nowhere (−0.06), and from 2012 to 2021 the real
yield fell by 0.24. The payoff follows: +1.71%, −0.26% and −1.19% a trip at the same 10% volatility. The rest of the rule did
its part: it saw the jumps, three quarters of the book was in bonds at the alarm, and a round trip cost 3 bp against the 41 bp it lost.

![How far the yield went after an alarm, in three stretches of years](../../../../knowledge/studies/2026-12-13_eda_real_yield_gate/report/path.png)

### Why, in the data

|  | 1963 to 1989 | 1990 to 2002 | 2012 to 2021 |
|---|---|---|---|
| alarms | 90 | 39 | 26 |
| the Fed followed (3-month bill at least 0.25 points higher after 63 sessions) | 49% | 18% | 16% |
| payoff when it followed / when it did not | +3.15% / +0.33% | +0.83% / −0.46% | −1.82% / −1.09% |
| payoff of all trips | +1.71% | −0.26% | −1.19% |
| of it: as many days out at random dates | +0.62% | −0.74% | −0.60% |
| of it: the alarm's timing ($t$) | +1.09% (2.1) | +0.48% (0.9) | −0.59% (−1.2) |

1. **The Fed stopped following.** Before 1990 the alarm paid where short rates went up afterwards, and only there. Since 2012
   even the four alarms the Fed followed did not pay, because the step was in the price. The alarm never foresaw the Fed: after
   any day of the same years the share is 43%, 17% and 11%. What changed is how often the Fed raised rates at all.
2. **Nothing at the alarm told which jumps would pay.** Eight states were tried, among them rising inflation, rising short rates
   and a flat curve. The best of six splits looks as good by luck one time in ten. From 1990 to 2002 rising short rates did tell
   whether the Fed would follow (5 of 10 alarms against 2 of 28), but those alarms lost more than the others.
3. **Bonds began to pay for being held.** A 10-year Treasury earned nothing over cash before 1990 and 4.2% a year from 1990 to
   2002; IEF 3.8% in the days of the second look. A day out used to be free and now costs.
4. **What tells the trips that paid from those that lost came after the alarm.** In the four that paid the real yield went on
   for 24 sessions, in the twenty that lost for three. Two of the four paid only 0.01% of the book.
5. **The funds and the real yield are not to blame.** IEF alone failed too (7 of 26 paid), and the old sample had stopped
   paying in 1990 with the same bond and the same ordinary yield.

### Scope comparison

The same years, 2012 to 2021, with another choice of what is sold, what is done, and when. S marks a sandbox run.

| what the rule acts on, or what is changed | payoff a trip, % of the book (paid) | without March 2020 | after 3x cost | at 10% volatility ($t$) |
|---|---|---|---|---|
| **all seven bond funds (the rule)** | −0.41 (4 of 26) | −0.20 | −0.49 | −1.19% (−2.8) |
| only Treasuries | −0.10 (7 of 26) | −0.07 | −0.14 | −1.04% (−3.1) |
| only TIPS | −0.18 (5 of 26) | −0.09 | −0.21 | −1.26% (−2.7) |
| only credit | −0.12 (6 of 26) | −0.04 | −0.14 | −0.62% (−1.3) |
| all seven, half of each | −0.20 (4 of 26) | −0.10 | −0.25 |  |
| keep them, short IEF against them | −0.22 (7 of 26) | −0.17 | −0.26 |  |
| the whole book, stocks and commodities too (S) | −0.44 (5 of 26) | −0.19 | −0.55 | −0.95% (−2.0) |
| the ordinary 10-year yield as the signal (S) | −0.19 (6 of 26) | −0.19 | −0.27 | −0.85% (−1.6) |
| a window of 10 sessions, not 21 (S) | −0.23 (9 of 50) | −0.21 | −0.32 | −0.97% (−3.7) |
| a window of 42 sessions, not 21 (S) | −0.49 (1 of 14) | −0.24 | −0.57 | −1.56% (−3.5) |
| back in after 21 sessions, whatever the yield does (S) | −0.36 (7 of 23) | −0.09 | −0.44 | −0.84% (−1.4) |

No choice pays. Selling stocks and commodities too adds nothing: at an alarm they are 6% of the money each, the stocks cost 0.04%
a trip and the commodities made 0.01%. What each sandbox run changes, what I expected (a loss, five times) and what would have
counted as promising were committed before the first run (3ed8f72b); none qualified.

### What to add

1. **Size the bonds as one bet, always, and stop timing them.** Treasuries, TIPS and credit are three names for one risk in a
   rate shock, and equal risk by group gives it three fifths of the budget. One budget for the three, measured by their loss
   per point of real yield, and short TIPS in place of TIP. Rough prior one in five that it beats the plain book, a judgement
   and not a chance to pass a formal review: bonds brought most of what the plain book earned over cash to 2021. Needs a short TIPS fund (not in the lake) and shocks from before 2003 or abroad:
   everyone knows how 2022 ended, so the years from 2022 on are no fair judge of it by themselves.
2. **Act on an alarm only when the curve is flat** (10-year yield less than one point above the bill), because with a steep
   curve a day out costs most. Rough prior: a pass probability of 0.07, under the 0.10 line, so first a look abroad without a
   trial. Long-bond futures of the UK, Canada, Japan and Germany are in the lake; their short rates need a free pull from FRED.

Dropped, with the number that drops it: forecasting the Fed (loses since 2012 even with perfect foresight, information ratio
−0.54), and the opposite rule, buying after a jump (lost 1.7% a trip before 1990; since 2012 half of its gain is March 2020).

**Too few events to say what would work:** four of the 26 alarms were followed by the Fed, and four came with a flat curve. More
settings on the same ten years would not change that; more countries would.

## What is kept

- **Code and data.** The [EDA folder](../../../../knowledge/studies/2026-12-13_eda_real_yield_gate/) holds the rule, every
  alarm since 1963, the par bond rebuilt from yields, the checks and the failure review. The [review
  folder](../../../../knowledge/studies/2026-12-13_rate_shock_episodes/) holds the 34 dated jumps of the real yield since 2003
  and the books' exposure day by day.
- **No clean slate.** Two looks are spent and count in any later test of this signal, and after the five sandbox runs the years
  to 2021 cannot confirm anything on it. The card is marked `confirmation: holdout_only`: a derived card gets its verdict from
  data from 2022 on, in one run, and no screen before the repo rule (goal G133) is in. What the rule earned after 2021 has not
  been read.
- **A measured warning for old yield data.** In the 1960s and 1970s the published 10-year yield runs on from one day to the next
  (correlation 0.22 and 0.18), so daily rules on those years look a little better than they were.
- **A measured warning for crisis-month tests.** Gates that know nothing and sit out half of the time pass our crisis-month test
  10% of the time, against 1.7% for a fair test, because at matched volatility they simply hold less.
- **Card.** IDEA-092 is in the graveyard; its `*role:*` line says that it is not kept as a gate.

## Next

Nothing from this theme is in hand. The two ideas above need the lead's word and a card number each.

1. **The first one is also a design question for the base book's next version:** count its bond sleeves as one group.
   `base_book_v1` itself will not run as drafted, because its chance to pass is under 0.1% (DX126). IDEA-090 sizes credit and TIPS
   for the other risk, a rush for cash, so their size should be set once, for both. It only matters to a book that holds them:
   the one frozen for the years 1970 to 1992 (goal G127) has neither.
2. **The second starts with data:** the short rates of four countries from FRED, then an EDA.

**What would reopen this card's question,** as a new card with its own plan: evidence from other countries that a jump of yields
goes on after an alarm, in years when their central bank announced its steps.
