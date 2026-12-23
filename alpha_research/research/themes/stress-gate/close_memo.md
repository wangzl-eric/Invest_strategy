# Close memo (结题书) — theme stress-gate

*Researcher etf-pairs-rv, goals G118, G123 and G129, 2026-12-13. The theme was opened on 2026-12-12, on the owner's
observation that the VIX curve inverted about two weeks before the base book's loss of March 2020, and closed by the lead
on 2026-12-13. One card: IDEA-089. For the owner, in Chinese: [share_report.md](share_report.md). Check: `python -m
alpha_research.lead deliverable --theme stress-gate --level final`.*

**In one paragraph.** The theme's only card, IDEA-089, asked whether the base book should sell its credit and
inflation-linked bond funds when one month of protection on the S&P 500 costs more than three months of it (the VIX closes
above the VIX3M). The lead closed it on 2026-12-13, without a trial (DX54). The owner's observation about March 2020 is
right: the alarm came two weeks before the book began to fall, and stepping out gained 5.0% on the four funds. It does
not repeat. The other 33 alarms of 2008 to 2021 lost 0.32% each on average (standard error 0.16%), and 24 of them lost
money. **The curve says that stock investors want protection. A run on bond funds needs something more, their own
investors asking for cash, and the curve cannot show that.**

| what | kind | made on | data to |
|---|---|---|---|
| Alarms, descriptive checks and panels: [eda_results.json](../../../../knowledge/studies/2026-12-13_eda_stress_gate/eda_results.json), [panels.json](../../../../knowledge/studies/2026-12-13_eda_stress_gate/data/panels.json) | new analysis | 2026-12-13 | 2025-09-30 |
| Three counted looks and the round trips shown with them: [p7_looks.json](../../../../knowledge/studies/2026-12-13_eda_stress_gate/p7_looks.json), signal ledger rows 52 to 54 | new analysis, each look run once | 2026-12-13 | 2021-12-31 |
| Weights and returns of the base book `rp_trend_book_v1`, run `d8cba4eb` | re-read of a recorded run, no new backtest | run of 2026-11-04 | 2025-03-25 |
| The rule inside the base book, with its return curve: goal G120, [PR 282](https://github.com/wangzl-eric/Invest_strategy/pull/282) | another researcher's exploration, not a recorded test | 2026-12-12, same numbers when run again on 12-13 | 2025-09-30 |

**Ruled out for the base book:** stepping out of these four funds when the VIX curve inverts, at this threshold or another,
and selling them short on the same signal.

**Not ruled out, because not tested:** a limit on their combined weight, one VIX hedge instead of selling and buying back
four funds, and a signal read from the funds themselves.

**Left for the base book:** no gate. March 2020 hurt because four funds that fall together were 46% of it.

## Question and thesis

Does the option market see a run for cash before bond funds fall, early enough and rarely enough to step out of the way?

- **Thesis.** Funds that owe their investors cash every day need days to sell their bonds. Option traders react within
  hours. So the VIX curve should turn first, and a daily rule could leave before the forced selling.
- **What it would earn.** A risk premium: the yield these bonds pay for being hard to sell in a run, without collecting it
  on the days when that risk is paid out.
- **When it would fail.** A slow rise in rates (`rates_rising`), a scare that ends within days (not measurable at the
  time), a jump with no warning (`vol_spike`), and a central bank that ends the run early (`qe_expanding`).
- **The rule.** LQD, HYG, EMB and TIP go to cash after two closes in a row with the VIX above the VIX3M, and come back
  after five closes in a row below it. One rule, fixed before any data was read.

*Intuition:* near-term insurance normally costs less than three-month insurance (the median ratio of the two is 0.89).
When it costs more, people want cover now.

## Cards

| card | goal | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-089 | G118 (card and EDA) | yfinance ETF bars, FRED VIX and VIX3M, the recorded base book | close | close (lead, 2026-12-13), no trial | the 33 alarms outside March 2020 lost 0.32% each on average; there is no net gain: with March 2020 counted, the 34 alarms still lost 0.16% each on average |

## What the data said

- **Who: weak.** Volume in the four funds runs at 1.30 times normal after an alarm, against 1.13 on other days.
- **Pressure: refuted.** Their volatility does not rise. Over the next 10 sessions it is 0.91 times the past quarter's at
  the median alarm, where the plan expected 1.5.
- **Trace: half right.** The curve is early: first or tied with VIX 30 in 10 of the 19 cases that reached it. It is not
  specific: in 22 of 41 alarms the VIX never got to 30.
- **Returns: not there.** The funds earn 2.35 bp a day while the gate is out, 2.11 bp while it is in. Of the three looks
  one is refuted and two are undecided ($t$ 0.79, −0.07 and 0.90).
- **Inside the base book the answer is the same.** Goal G120 wrote the rule separately: the same 41 alarms on the same
  days, and gains and losses that correlate 0.99 with mine, alarm by alarm. The gate cut the book's worst fall from 7.3%
  to 3.5%, all of it in March 2020. Leave February and March 2020 out, and the worst fall is 3.0% without the gate and
  3.5% with it. (G120 uses the screen's engine; the recorded run's own figure for March 2020 is 7.0%.)
- **Selling short is no better** (described in the EDA, not run). A short position earns the same payoff a second time, so
  it would lose about another 0.32% an alarm, before the borrow fee and the funds' yield. It also faces the rebound with a
  loss: LQD rose 4.3% on 13 March 2020, in the middle of the run.
- **A recorded test could not have settled it.** It would compare the worst tenth of the 60/40's months, of which there
  are 22. At the effect written down beforehand it would pass 11% of the time.

![Gain from stepping out at each of the 34 alarms to the end of 2021](../../../../knowledge/studies/2026-12-13_eda_stress_gate/figures/payoff.png)

*How to read it: one bar per alarm, what stepping out of the four funds gained over holding them, before cost. Grey is
March 2020, the episode that gave the idea; it is not in the averages. If the rule worked, most of the other bars would
be above zero.*

Every alarm day by day, with the prices around it: the [interactive page](../../../../knowledge/studies/2026-12-13_eda_stress_gate/report/2026-12-14_IDEA-089_VIX倒挂撤信用基金_数据探索.html)
(download it to open).

## What this failure taught

1. **One episode is a question, not evidence.** The idea came from March 2020, so the plan left that month out of every
   recorded number before any data was read. It decides the answer: with it the base book gains 1.6% of NAV, without it
   the book loses 0.2%, both before cost.
2. **A warning has to be about the thing that hurts.** The VIX curve reads fear in stocks. What hurts these funds is
   investors asking for their money back. A signal for that has to come from the funds themselves.
3. **Leaving is half of a rule.** In September 2008 the funds were down 19.8% at the worst point and only 1.7% when the
   rule let them back in. In March 2020 it was 17.1% and 5.0%. A gate needs a tested way back.
4. **The size of the position did the damage, not the timing.** The book held 46% of NAV in these four funds at the
   March 2020 alarm. It was above 40% at six of the 40 alarms for which its weights are saved, the last one in March 2025.
5. **Check that the tool can run the rule before planning the test.** `signals condition` applies a gate only on the
   book's month-end rows. The recorded VIX gate of IDEA-047 fired on 121 sessions and changed 5 of 209 month-ends, so its
   FAIL said little about a daily gate.

- **Closed:** stepping out of these four funds when the VIX curve inverts. The lead ruled out another try at a different
  threshold. The trouble is what the funds do after an alarm, not how the alarm is counted.
- **Narrowed:** the rule helps only in a run for cash. In a rate shock the curve rarely inverts: no alarm from May to
  September 2013, three short ones in 2022.
- **Still open:** whether a signal of the selling itself, such as fund outflows, would do better.

## Other patterns seen (observed, not tested)

None is a finding, and none changes the decision.

- **Gold rose after alarms:** +1.43% in five sessions against +0.11% on other days, 2.2 standard errors. It is the largest
  of 18 comparisons, so chance alone could produce it.
- **TIP and LQD were weak at 21 sessions,** 1.8 and 1.5 standard errors below their ordinary return. By then the gate is
  usually back in.
- **No alarm in the bank run of March 2023.** The ratio peaked at 0.995.
- **Seven of the 41 alarms sit on a date everyone knew about:** elections, referendums, a debt ceiling. There the curve
  prices the date, not a run.
- **The month-end decides how much a run costs the base book.** In 2008 its trend gate took the four funds to zero on
  1 October, before the worst weeks. In 2020 the fall ran from 9 to 18 March, between two rebalances.

## What is kept

- **Code and data.** The [EDA folder](../../../../knowledge/studies/2026-12-13_eda_stress_gate/) holds the rule, the 41
  alarms with their events and the book's weight at each, the checks, and a page that shows any alarm day by day.
- **No clean slate.** Three looks are spent (ledger rows 52 to 54) and count in any later test of this signal on these
  funds. Goal G120 has read the book's returns on all 41 alarms to 2025-09-30, so only later data could confirm it.
- **A bug found on the way.** The library signal `vix_term_ratio` lost every Friday close, so on Monday it showed
  Thursday's. This EDA did not use it. Goal G123 ([PR 288](https://github.com/wangzl-eric/Invest_strategy/pull/288)) fixed
  it and read the recorded results again: none of the 209 month-ends of IDEA-047's test changes, and its FAIL stands.
- **Card.** IDEA-089 is in the graveyard. Its `*role:*` line, which the card check requires for a conditioner there, says
  that it is not kept as a gate.

## Next

Nothing from this theme is in hand. **Two directions are left for later. Neither is tested, and neither has a card.**

1. **A limit on the combined weight of LQD, HYG, EMB and TIP,** at a level fixed in advance. It needs no signal and no
   timing.
   - *Why it may help:* after the rebalance of 2 March 2020 the four funds were 39.7% of NAV, and they took 6.3 points off
     the book in eight sessions.
   - *Why the book's own limits do not do it:* the draft of [`base_book_v1`](../../pool/base_book_v1/manifest.yaml) limits
     each sleeve's share of risk to 40% and each ETF to 25% of NAV. Risk is read from past prices, and these funds looked
     calm: goal G114's review has LQD at 4.6% volatility at the last rebalance and 47.4% in the run.
   - *First step:* read the group's weight in the base book that runs next. That may not be this draft:
     [PR 296](https://github.com/wangzl-eric/Invest_strategy/pull/296) (not merged) puts its chance to pass the review
     under 0.1% and proposes a simpler book of stocks, Treasuries, commodities and trend. That one holds none of the four
     funds, so the limit matters only when credit or inflation-linked bonds are in the book.
   - *Where the level should come from:* the loss the owner accepts, not a backtest. The two large runs took 17% and 20%
     off these funds, so every 10 points of weight cost 1.7 to 2.0 points of NAV.
   - *What it costs:* some yield every year.
   - *Close relative:* goal G114's card IDEA-090 ([PR 294](https://github.com/wangzl-eric/Invest_strategy/pull/294), not
     merged) sizes each of these funds on its own worst volatility so far. The two overlap, and each would count as a trial
     of the base book.
2. **One hedge instead of selling and buying back four funds:** VIX futures, or the fund VIXY that holds them. Goal G120
   raised it, because trading cost was about 1.4 of the 1.9 points that the other 40 alarms lost in its book.
   - *What it would not fix:* the alarms stay the same, and most lead nowhere. In 18 of the 41 the VIX had already made its
     highest close before the rule acted, so the hedge would be bought after the jump.
   - *Data:* in the lake since 2026-12-13 and waiting for the owner's sign-off (goal G117,
     [PR 280](https://github.com/wangzl-eric/Invest_strategy/pull/280)); not read here. VIXY starts in January 2011 and the
     futures in April 2012. Neither covers 2008, so March 2020 would be the only large run for cash in the sample, and it
     is the episode that gave the idea.

**What would reopen this card's question,** as a new card with its own plan: a signal of the selling itself. Fund outflows
wait for data (goal G91). The funds' discounts to net asset value are not in the lake.
