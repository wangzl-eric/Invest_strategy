<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177). A proposal and one plan. Nothing here was run. -->
# Overfitting as dependence on tuning, in and out of sample: a proposal

The owner's rule (2026-12-20): a strategy that depends too much on its tuning is overfit; judge it by how results change with the parameters, in sample and
out of sample. Real data only. DX156 (same day): splitting real history again, walk-forward or CSCV, is the standard form of this and counts as real data.

## 1. What we have, and what is missing

| tool | run on | in or out of sample | reads the owner's rule? |
|---|---|---|---|
| review's parameter sensitivity, each number at 0.6, 0.8, 1.2 and 1.4 times | the whole review window | **mixed, no split** | half. Shown only; no check reads it |
| the same, on our one trend book (`d8cba4eb`) | five top-level numbers (Sharpe 0.45 to 0.51, flat) | mixed | **it never moved the trend lookbacks**: they sit one level deeper in the manifest, and the code changes top-level numbers only |
| walk-forward segments | 6 windows after the first 40% | by time | no: the parameters are fixed, nothing is chosen again |
| kill check: validation Sharpe over train Sharpe, at least 0.5 | fixed split | in against out | yes, but for the chosen setting only, not its neighbours |
| "plateau" checks in sandboxes (G155, G156, G157) | train years | **in sample only** | half |
| CPCV | nothing: no caller | none | no |
| DSR with the trial count | whole window | by formula | **no**: our code sets the luck bar from the count and the length alone. The published formula uses how far the tried settings differ, so it rises when results swing with the tuning. Ours does not |

**So the owner's sentence is not tested anywhere today.**

## 2. The proposal

**Grid.** Every tunable number, nested ones included, at 0.6, 0.8, 1, 1.2 and 1.4 times, one at a time, then the two most sensitive together. Structural
choices that act like a number (number of votes, weekly or monthly) as their own rows. The grid is written before it runs.

**In and out of sample.** Inside the train period, by time: choose on the years so far, score on the next three, four times. Every day is real and every score
comes after its choice.

**Two readings.**
1. *How flat?* The lowest of the plus and minus 20% neighbours over the chosen setting's Sharpe ratio, and whether the chosen point stands more than 2 standard errors
   above its neighbours' average, $SE = \sqrt{2(1-\rho)/T}$ with $\rho$ their daily correlation and $T$ years. Two settings with correlation 0.95 over 12 years: 0.09.
2. *Does the ranking last?* Rank correlation between in-sample and next-years Sharpe across the grid, and where the in-sample winner lands in the next years.
   When the surface is flat the ranking is noise and is not read.

**Flag, do not pass.** *The flag is a proposal. What it does (shown, or a stop before the final run) is a new gate, so it is the owner's choice 4.*

| flag | threshold from | status |
|---|---|---|
| any tunable number moved by 20%, halved or doubled keeps less than half the Sharpe ratio, or changes sign | the owner's own kill line, `is_oos_sharpe_ratio_min: 0.5`, used a second time | **the one line proposed** (half and double added after the example, PR 363) |
| the chosen point is a spike (above 2 SE) and the in-sample winner is below the grid's middle in more than half the later periods | 2 SE is the usual 5% level; half is a coin toss | **withdrawn** after the example: it rings on a lead of 0.01. The ranking is shown only |

**What the owner is asked (choice 4):**
- *Show first (recommended).* Every formal review writes lit or not lit, and the lead answers a lit one in writing. After five formal reviews or on 2027-06-30, whichever comes first, the lead brings every case back and asks whether it should block.
- *Block now.* Lit means no final run. Two ways out: fewer or coarser parameters, as a new spec and a counted trial; or the owner's written word.
- *Either starts only when the tool exists.* Today's review cannot move nested lookbacks and the trend code refuses other speeds. Building it is a goal of its own.

Under my recommendation a flagged strategy is shown as flagged in its review and the lead answers it in writing; whether it may also be refused its final run is the owner's. No flag proves nothing: G179 found no large study showing that flat strategies go on to earn.
Four later periods are few, so the second flag will miss much.

**CPCV and the published overfitting probability (PBO, by CSCV).** They cut real history into blocks and use every combination as train and test. Every day is real and nothing is drawn at random.
But some combinations train on later years and test on earlier ones, which nobody could have done. It is weaker evidence than going forward
in time. DX156 settled the first half: it counts as real data. Use it as a second number beside walk-forward, shown, never a gate. The combinations overlap, so thousands of them are not thousands of tests.

**DSR.** Show the published version (spread of the tried settings) beside ours. Changing the gate is the owner's decision and a new rule set.

## 3. The holdout

One run of the frozen parameters, as today. May neighbours be shown on it after the verdict?

| option | cost |
|---|---|
| A. Never | a lucky spike that passes is not seen |
| **B (recommended). After a PASS only, the plus and minus 20% neighbours, shown.** They can flag a fragile pass and never change the verdict | those years are then read for the whole family; no second design can use them |
| C. After any verdict | after a FAIL a good neighbour becomes a reason to try again. That is how overfitting starts |

## 4. What this cannot catch

- A flat surface says nothing about choices that are not numbers: which markets, which years, which of twenty ideas we kept. The trial count and DSR stay.
- A rule with no parameters can still be overfit by selection: the stocks picked by ticker letters in Arnott, Harvey and Markowitz (2019).
- Neighbours hold nearly the same positions, so they are lucky together.

## 5. Worked example: the first plan (run as `plan_d.md`, result in section 6)

**Strategy:** `rp_trend_book_v1`, the book of recorded run `d8cba4eb`. It is our only recorded book with tuned lookbacks, its years have been read, and its review never moved them.
IDEA-103's 12-month vote was the lead's other suggestion: its years 1970-1992 are reserved (RES-001), so it is not used.

- **Data:** the run's own prices and cash, 2005-09 to 2021-12-31. Nothing later. The recorded entrypoint, 5 bp.
- **Grid, written now:** all trend lookbacks together (EWMAC 8 to 64, breakout 20 to 320) at 0.5, 0.6, 0.8, 1, 1.2, 1.4 and 2 times, rounded to whole days; then `vol_window` and `cov_window`
  at 0.6, 0.8, 1.2 and 1.4. 15 settings. Structural rows: EWMAC only, breakout only. 17 runs.
- **Splits:** choose on 2005-09 to 2009, 2012, 2015, 2018; score on the three years after each.
- **Read:** section 2's two readings and flags, the published DSR with these 17 beside ours, and PBO on 8 blocks (70 combinations), shown.
- **Check first:** the 1.0 setting must give the recorded run's weights on the same days, or the example stops.
- **Counting:** train sandbox (DX136): logged, not a trial. It changes nothing about the recorded verdict (FORCED; gates KILL).
- **Not blind:** the book's train Sharpe and the flat rows of its five other numbers are known.

**Go given** by the lead on 2026-12-20, after the six corrections of PR 359. Its flags are a trial of the rule, not a rule in force.

## 6. What the example showed, and the revised proposal

Run 2026-12-20, real ETF returns 2005-10 to 2021-12, all read before; page `overfitting_example.html`, numbers `results/plateau.json`. The recorded weights came back to 7e-14.

- **The choice among these 17 settings did not matter.** Sharpe ratios 0.52 to 0.66, the chosen one 0.61. Trend lookbacks halved: 0.52; doubled: 0.66. No flag on what was tried. By the plan's own rule the surface is not flat ("EWMAC only" is 2.2 standard errors away), so the ranking is read.
- **The drop is not explained.** All 17 fall from the first half to the second (chosen 0.76 to 0.44), but they are near-copies (daily correlation 0.971 or more), so they fall together whatever the cause. The years, luck or the book's design: this table cannot tell them apart. The drop is 0.6 standard errors, so it may be nothing. In 2013-2015 even the best setting lost (-0.32).
- **Choosing did not pay.** The in-sample winner beat the chosen setting by 0.03 on average over four later periods (+0.00, +0.24, -0.01, -0.11). The ranking held three times and reversed in 2019-2021.
- **CSCV:** the winner lands below the middle in 29% of 70 halves; about half would be luck alone. The halves overlap, so this is a rough reading.

**Corrections to section 2, made after seeing this result (post hoc), so a proposal to try on other books and not a rule.** Section 2's flag table already carries them. **The revised check has not been run in full, even here:** half and double were tried on the trend lookbacks only, not on `vol_window` and `cov_window`.


| section 2 said | problem | now |
|---|---|---|
| move each number by 20% and 40% | a 20% move of the trend lookbacks leaves a daily correlation of 0.997 to 0.998 with the chosen book; it can hardly fail | add half and double, and print the correlation |
| a spike is a lead above 2 SE over the neighbours' average | it rings on nothing: in the second half `vol_window` leads by 0.01 Sharpe and that is 2.2 SE, because the average of the two neighbours is almost the chosen book | dropped. **One flag is left:** a moved number keeps less than half the Sharpe ratio, or changes sign |
| the winner's later place as part of a flag | four periods cannot tell | shown only |
| the published DSR "rises when results swing with the tuning" | true, but the other way round it is much looser: with 17 near-copies its luck bar is 0.08 against our 0.50, and the DSR 0.98 against 0.67 | shown beside ours, **never instead of it** |

**The three deepest drawdowns** (event-study module, re-read of `d8cba4eb`; pages in `episodes/`, numbers in `results/episodes.json`). Observed, not tested:
- March 2020 (-7.3%): inflation-linked, emerging-market and corporate bonds, not stocks. Real yields rose 1.1 points in 12 days and the monthly book did not trade.
- May to June 2013 (-2.2%, the steepest leg of a 34-month slide of -3.0%): bonds again, real yields up 1.3 points. The trend gate went to 89% cash on 3 June, after 1.7 of the 2.2 points.
- May to June 2006 (-2.6%): gold and foreign stocks; real yields barely moved.
- The fast setting lost least in all three sharp falls and most in the long slide (-3.8% against -2.1% for the slow one). No speed was right each time. A rule from this needs a card and other episodes.

**What the review would need** (a goal of its own, after the owner's choice 4): reach nested parameters; trend scaling numbers between Carver's printed speeds (today `EWMAC_SCALARS` refuses any other speed);
the same table for an earlier and a later part of the window. One book that passes does not show the flag can ring: it should first be read on our other recorded books.
