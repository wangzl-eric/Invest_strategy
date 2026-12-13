# Sandbox plan: can the pair's exits be made to pay? (training years only)

*Written 2026-12-13 by researcher etf-pairs-rv (lead goal G131/G134), before the return of any changed rule was read.*
*Allowed by the owner the same evening (DX136): on data to 2021-12-31 rules may be refitted as often as needed. Nothing
here is a trial or a look; `run_look` is not used. Every run gets a line in `sandbox_log.jsonl`. A design that comes out of
this folder is judged only on 2022 onward, once, with the owner's yes (`confirmation: holdout_only`). Nothing after
2021-12-31 is read, not even a count.*

**The owner's question, by voice:** what was the dollar in each of the 28 exits, and is the time at which the rule buys back
wrong?

**Already seen when this was written.** The recorded exits (ledger rows 57 and 58), the comparison of what is protected, the
failure review, the 28 event charts (run 1 of the log: they also show the 21 sessions after each buy-back), and the results
of drawdown-leaders' study of VIX hedges on IDEA-089's alarms. So the options below were chosen knowing the past. Only the
choice among them is blind.

**Yardstick.** The stand-in mix of the EDA. Decided at a close, traded at the next open, three times each ETF's measured
cost, in percent of the whole mix.

## 1. How long to stay out (the owner's question)

Every recorded alarm is taken on its own and bought back after 1, 2, ... 40 sessions. Shown: the mean payoff and the number
of exits that gained, for the four exits inside the two known runs and for the 24 others apart. Three lines: the pair on the
whole mix, the pair on the four funds, the VIX curve alone on the four funds. 120 numbers, a description.

**Reading, fixed now.** "The time out is the problem" if some number of sessions brings the 24 others to zero or better
while the four in the known runs still gain on average. If no number does, the buy-back is not what breaks the rule.

## 2. Which changes are tried: 20, in three steps

Each step keeps the pick of the step before. Step 1 and 3 change the state of the gate, so a new alarm can ring as soon as
the book is back.

| step | recorded | tried instead | why it could help |
|---|---|---|---|
| 1 buy back | the average of both readings under 0.50 | after 5, 10, 20 sessions | the plainest change |
| | | VIX under VIX3M for five closes | the dollar's reading measures how fast it rose, not how high it stands: in September 2008 it fell back in ten days while the curve stayed inverted |
| | | no new low of the mix for five sessions | nobody is forced to sell any more |
| | | a close above the one of the alarm day, at the latest after 40 sessions | the alarm was wrong: pay little and go back |
| 2 sell, and hold instead | the whole mix, cash | everything but Treasuries, cash | Treasuries rose in both runs |
| | | the four funds; the three credit funds; LQD and HYG only; each into cash, into Treasuries (IEF), into gold (GLD) | after IDEA-089's alarms gold and long Treasuries rose while LQD and HYG fell |
| 3 act on | every alarm | only when the mix stands at its lowest close of 21 sessions, on the alarm day or within ten sessions | forced selling shows in the price |
| | | only when the credit reading is at 0.80, on the alarm day or within ten sessions | a squeeze hits credit; it was at 0.80 or more at the three timely alarms, which I knew |
| | | only when VIX is 1.10 times VIX3M, on the alarm day or while the recorded alarm is on | shallow inversions had no content in the study of VIX hedges |

IEF and GLD are bought in the amount that has the same volatility as what is sold (63 sessions, at the close of the alarm),
on top of what the mix holds, at three times their own cost.

For IDEA-089's rule (the VIX curve alone, its own buy-back) step 2 is shown as well: 10 more. It cannot be picked.

## 3. How the candidate is picked, and when it counts as better

- **The number.** Alarms at most 42 sessions apart are one episode. The episode that paid most is taken out. $F$ is what the
  other exits gained in all, divided by what they lost in all. It asks: if the best event had not come, would the gate
  still pay for itself? It has no unit, so a narrow and a wide protection can be compared.
- **The pick.** In each step the option with the highest $F$. An option with fewer than ten exits left cannot be picked. A
  difference under 0.05 goes to the recorded way.
- **The line.** (a) $F$ of the final pick is at least 1. (b) Luck: the three steps are repeated in 500 worlds in which the
  signals are moved against the returns by a random number of sessions (at least 63, around the end). At most 10% of the
  worlds may end with an $F$ as high. This prices the 20 tries.
- **If it misses the line** it is still handed over to the bench of G134, marked as missed, and I advise against opening the
  holdout for it.

## 4. What tells a timely alarm from the others

Described at the close of each alarm, as the gate sees it: distance under the 63-session high, the ten-session moves of the
dollar, euro, yen, gold, two-year and ten-year Treasury yields and SPY, the dollar's reading, VIX over VIX3M, the credit
reading, the funds' liquidity reading, the median VIX of the 63 sessions before (a calm stretch?), and sessions to the next
or last scheduled Fed decision. Fund discounts and redemptions: no data before 2017, so none is shown.

**What the dollar was.** *Rates*: the two-year yield rose in the ten sessions. *Haven*: it did not, and the yen or gold rose
against the dollar. *Dollars only*: it did not, and both fell. No daily foreign yields are in the lake, so the US two-year
stands for the gap.

**Reading, fixed now.** A number tells them apart if the three timely alarms are all among the six most extreme of the 27
(three timely, 24 outside the known runs) on one side. A random number does that in 0.7% of cases on a given side, so among
13 numbers, both sides, about one time in six. A kind tells them apart if all three timely share it and at most six of the
27 have it. Three events prove nothing either way.

## 5. IDEA-089: the direction was right, but it did not pay

For its 33 counted alarms on the four funds at equal weight, the mean payoff is cut into parts that add up: minus the return
of the ten sessions after the alarm's close (what its figure shows), the move from that close to the open at which it
trades, the sessions between the tenth and the buy-back, and three times the cost. Each with and without September 2008.

## 6. Handed over

`candidate.py` (the alarm as a function of data to each close, and what is held while it is on) and the dates it gives to
2021-12-31, in the form the bench of G134 asks for: an alarm, an action, costs.

## Corrections (2026-12-13, after the run; nothing above was changed)

- The table of section 2 holds 19 changes, not 20. The luck check repeats what the table holds, so it is not affected.
- Section 4 names 14 numbers, not 13. By chance at least one of them separates the three timely alarms about one time in
  six, as stated. None did.
