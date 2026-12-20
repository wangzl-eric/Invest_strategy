# Stage B, controls of the tree model (DX80) — IDEA-093

*2026-12-13 · researcher etf-pairs-rv, goal G131 · lines fixed in [eda_plan.md](eda_plan.md) §5.7 before any data · code:
[liq_model.py](liq_model.py), committed before the run (70603829) · numbers: [data/controls.json](data/controls.json), every
world in [data/controls_worlds.csv](data/controls_worlds.csv) · scikit-learn 1.9.1. The real squeezes were never paired
with the real inputs.*

**Result: the tree model fails and stops.** It finds a pattern that I planted in 12 of 100 made-up worlds. The plan asked
for 50. Look P7-3 will not be run and nothing is tuned.

| control | intuition | line | trees | linear partner |
|---|---|---|---|---|
| Leaks | If an input changes when later data is cut away, the model has seen the future | exact | **passed**: 20 random dates, largest difference 0; 0 training labels reach into a scored block | same inputs |
| Random inputs, 100 worlds | Feed it pure noise; a good score means the scoring is broken | mean AUC 0.45 to 0.55 | **passed**: 0.483 (standard error 0.015) | 0.506 |
| Squeezes moved to random dates, 100 worlds | Keep the real inputs, break only the link with the squeezes | mean AUC 0.45 to 0.55, and at most 15 worlds better than luck | **passed**: 0.480 (0.018), 8 worlds | 0.493, 1 world |
| Planted pattern, 100 worlds | Put in an answer I know and see whether it is found | at least 50 worlds better than luck | **failed**: 12 worlds, AUC 0.629, 0.63 of 4 squeezes caught | 19 worlds, AUC 0.603 |

*AUC* is the chance that a squeeze day gets a higher score than an ordinary day of the same two-year block; 0.50 is
guessing. *Better than luck* means that at most one in ten random shifts of the same alarms catches as many squeezes.

**In sample against out of fold** (DX97). On random inputs the trees score 0.952 in sample and 0.483 out of fold; with the
planted pattern 0.960 and 0.629. The in-sample number is the same whether there is something to learn or not, so it says
nothing. The reason is the count: 30 squeeze days among 3,408, in four clusters, against 15 inputs.

![AUC in sample and out of fold in 300 made-up worlds](figures/worlds.png)

*One dot per made-up world. Grey: in sample. Blue: out of fold. Black bar: the mean.*

**Was the test fair?** Yes. (Added after the result; it changes no verdict and tunes nothing.) On the same 100 worlds a gate
that was *told* the pattern beats luck in 79, so the line of 50 could be reached
([data/controls_fairness.json](data/controls_fairness.json)). I then planted more squeezes into the same inputs, to see what
the models lack ([data/controls_lessons.json](data/controls_lessons.json)). Worlds of 100 that beat luck:

| planted squeezes in 13.6 years | told the pattern | trees | linear partner |
|---|---|---|---|
| 4 | 82 | 23 | 30 |
| 8 | 95 | 34 | 51 |
| 16 | 100 | 65 | 67 |
| 24, see the note | 100 | 56 | 49 |

*Intuition:* the pattern is the same in every row; only the number of examples changes. With 4 examples the trees mostly
learn something else. They cross the line of 50 between 8 and 16 examples, two to four times what the seen years hold.

![Worlds that beat luck, by the number of planted squeezes](figures/lessons.png)

*Two notes.* The plan wanted 60% of the planted squeezes to begin on a day when the curve and the dollar are both high. In
the control it came out at 53%, because worlds with squeezes too close together were drawn again and such days come in
clusters. At the planned 60% (first row) the trees reach 23 of 100, still far under 50. With 24 squeezes those days run out
and only 46% begin on one, so the last row is an easier pattern to miss and not a fair step up from 16.

**What follows**
- The shortage is in the events, not in the choice of model: the linear partner, with five inputs and no interactions, does
  not pass either. The only gate that can be used with four squeezes is one whose rule is fixed in advance, like the pair
  and the five signs.
- The trees' importance on noise (DX80, B5) was not computed, because no real fit will be read.
- The plan replaced DX87's random-price reference by the moved labels. With the model stopped, the question falls away.
- Choices the plan left open were fixed in the code before the run: blocks end on 1 June of even years; AUC is read inside
  each block that holds a squeeze, because raw scores of two models are not comparable; made-up squeezes keep the shapes of
  the real ones and lie at least 64 sessions apart; luck inside a world uses 500 shifts; inputs are rounded to a grid (0.01
  for percentiles), which makes a fit take milliseconds instead of half a second.
