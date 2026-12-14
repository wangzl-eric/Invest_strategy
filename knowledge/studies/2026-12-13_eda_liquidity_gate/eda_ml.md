# Stage A, ML EDA of the tree model (DX80) — IDEA-093

*2026-12-13 · researcher etf-pairs-rv, goal G131 · data 2008-06-06 to 2021-12-16, seen years only · code:
[liq_stage_a.py](liq_stage_a.py) · numbers: [data/checks_ml.json](data/checks_ml.json) · the model and its tests are fixed
in [eda_plan.md](eda_plan.md) §5.6 and §5.7. Inputs and labels are described apart here. No input was paired with a
label, so nothing on this page is a look.*

**In one sentence.** The trees would have to learn from four squeezes, and every model of the seven-block scheme sees
only three or four of them.

**A1 Sample.** *Intuition: count events, not rows. A squeeze that lasts 31 sessions teaches one lesson, not 31.*
- 3,408 sessions, 30 of them squeeze days (0.9%), in 4 squeezes. Cut into ten-session windows, 7 hold a squeeze day and
  about 334 do not.
- One squeeze owns 18 of the 30 days (autumn 2008) and another 9 (March 2020). The other two have 2 days and 1 day. The
  plan therefore weighs each squeeze the same, whatever its length.

| block | sessions | squeeze days | squeezes |
|---|---|---|---|
| 2008-06 to 2010-05 | 499 | 18 | 1 |
| 2010-06 to 2012-05 | 506 | 0 | 0 |
| 2012-06 to 2014-05 | 501 | 0 | 0 |
| 2014-06 to 2016-05 | 504 | 1 | 1 |
| 2016-06 to 2018-05 | 504 | 2 | 1 |
| 2018-06 to 2020-05 | 502 | 9 | 1 |
| 2020-06 to 2021-12 | 392 | 0 | 0 |

**A2 Labels.** *Intuition: if squeezes sit in a few years, a model can score by knowing the year.*
- Squeeze days fall in 2008, 2014, 2018 and 2020 only. Three of seven blocks have none, so no hit can be counted there,
  only false alarms.
- The share of squeeze days runs from 0 to 3.6% between blocks. AUC is therefore read inside a block and then averaged.
- A label at $t$ looks at the ten sessions after $t$. The ten sessions before a scored block are dropped from training.

**A3 Each input alone.** *Intuition: an input that drifts over the years tells the trees which year it is. It does not
tell them that a squeeze is coming.*
- No missing value in 15 inputs from 2008-06-06.
- The eleven signs are percentiles of their own past, so they share one scale. Between 3% and 22% of their variance lies
  between years.
- Three of the four setting inputs mostly mark the period: the size the mix needs to reach 10% (47% of its variance is
  between years; yearly mean 1.98 in 2009, 5.70 in 2012), bank reserves (43%) and the stock-bond correlation (40%). I kept
  them, because the plan names them, and I expect them to cost the trees accuracy.
- Bank reserves change once a week (68% of days unchanged). The rest change daily, as often as the prediction.
- Day-to-day correlation is 0.77 to 0.97 for the signs and up to 0.997 for size, so a year holds far fewer than 250
  separate readings.

**A4 Inputs together.** *Intuition: fifteen inputs that all say the same thing are one input.*
- They are fairly separate: about 10 independent directions out of 15 (one over the sum of squared variance shares). The
  first three factors hold 20%, 15% and 9% of the variance.
- Closest pairs (rank correlation): Baa spread and credit funds +0.57, dollar and breadth +0.56, failed hedges and the
  jump in yields +0.55, breadth and TIPS +0.49, credit funds and breadth +0.48.
- Ten directions and four squeezes: with more directions than events, some input will always separate the events by
  accident.

**A5 Premia and no-model references.** *Intuition: name the money that comes without any model, so that it is not
mistaken for skill.*
- The mix earns the equity, term, credit and commodity premia over cash. Any gate that is out gives them up on those days.
- References for stage C: always in; the VIX curve alone (31 alarms, out 14.5% of sessions); the owner's pair (28, 12.0%);
  the five signs (4, 2.1%).

**A6 Power.** *Intuition: with four coins, only an extreme result tells a good coin from a fair one.*

| chance that random dates catch one squeeze | squeezes needed out of 4 for p ≤ 0.10 | pass probability if the gate truly catches 40% | 60% |
|---|---|---|---|
| 3% to 10% | 2 | 0.52 | 0.82 |
| 15% to 20% | 3 | 0.18 | 0.48 |

A gate that is seldom out can be told from luck on two hits. A gate that is out often cannot. This is a ceiling: it
assumes the model already knows the pattern, and the trees must first learn it from three squeezes. Whether they can is
the planted test of [controls.md](controls.md).
