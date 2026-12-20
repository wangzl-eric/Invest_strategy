<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177). A plan and options. Nothing here was run. -->
# Replacing made-up data with real data: plan and options

*Revised 2026-12-20 after DX156 and the independent check (PR 361): the reference class no longer feeds the 10% line, code checks are decided, and G127's formula prior waits for the owner.*

## 1. What has an honest replacement

| question | today | replacement | data | what we stop claiming |
|---|---|---|---|---|
| How sure is this Sharpe ratio or mean? | resampled interval | formula (PSR's standard error; Newey-West t) | real | nothing. Short samples read slightly too sure (G179's review, section 3). On the four saved reviews the formula's low end is 0.02 to 0.05 lower, so the final-run check gets slightly easier there |
| Was the best of N just lucky? | best of N random signals | DSR's luck term with N | formula | an exact line for N settings that nearly copy each other; the formula is then too strict |
| Can this test see the effect? | planted markets | formula with a written effect and its source; beside it, how often real premia passed a test of that length | formula, real history | the chance of passing several checks at once, when one has no formula (drawdown) |
| Does this gate let worthless signals pass? | planted markets | none. On real markets nobody knows which signal is worthless | none | the false-pass rate of a set of gates. We keep each test's own level (5% means 5%) |
| Is the code right? | planted markets | none needed: it is not a claim about markets | made-up, allowed for code checks only (DX156) | nothing |

**A count from real history, background only** (part B, `results/calibration.json`): of 81 real five-year windows of nine streams (five US stock factors; stocks, a commodity basket,
commodity trend and carry), 23 reached t = 2 (28%). After publication, 23 windows are left, all of the five US stock factors, and 2 passed (9%).
**Two of 23 cannot carry a 10% line.** Its exact 90% range is 2% to 25%, wider in truth because the factors share years. On daily returns the same windows give 3 of 23 (13%), and if
the true rate were 10%, 2 or fewer would come up 59% of the time (`recount.py`, written after the result was known). The publication years are from memory. `plan_b.md` says none of its data had been read; in fact `measure.py` had read the
1993-2021 rows of stocks, the Treasury and the commodities eight minutes earlier, for second moments only. The 23 windows are not among them.

## 2. The 10% line (DX130): what may feed it

*Revised after the re-check (PR 361, N1). It loosens the line for some cards and the line is the owner's (DX130), so it is asked alone and never answered by a general "as recommended".*

| option | how | cost |
|---|---|---|
| **A (recommended)** | Formula with the real standard error, effect from an outside source with a discount written first. **Two checks always count, together: significance, and significance after costs. A number without either is not valid.** Any other check without a formula is named and left out, so the number is an **upper bound** | **looser for some cards**, by how much depends on what is left out: the table below |
| B, stricter | A, and the real count for that kind of idea must reach 10% too (my first recommendation, withdrawn) | the one count we have is 2 of 23 (9%), so every idea of that kind stops; its 90% range is 2% to 25%, and on daily returns it is 3 of 23 (13%), so every one goes through. Other kinds have no count and stop until there is one |
| C | No chance at all. State the years needed to see the written effect; run only if we have them | no false precision. At Sharpe 0.3, t = 2 and even odds that is 44 years, so almost nothing would run |

| card | old number, all checks | formula, significance only | formula, after costs too | working (`two_cards.py`) |
|---|---|---|---|---|
| IDEA-075 | 0.00 | **39%** | **0.1%** | effect 0.04 of a day's volatility; the real look read 0.069 at t 2.36, so one standard error is 0.029 and 0.04 is 1.37 of them, 0.28 short of 1.645. Break-even cost 2.41 bp a side, real cost 4.83 bp: after costs the effect is -0.04 |
| IDEA-105 | 5.8% | not read alone | **at most 9.7%** | its saved months are after costs already; its second test (without the first 12 months) is left out |

**Where 0.069 comes from.** IDEA-075's first real look (P7-1) saved a `slope` of 0.000347 in
[`p7_looks.json`](../2026-12-07_eda_idea075_macro_announcement_days/p7_looks.json). The score is 1 on an announcement session and 0 otherwise, so the slope is how much
more an ETF returned on those sessions than on its others, with returns first scaled to 8% a year. One day at 8% a year is 0.08/√252 = 0.00504, and
0.000347 / 0.00504 = 0.069 of a day's volatility. The EDA's own text gives the same reading, 0.07 (`eda.md`, first section). **The 0.04 is the same quantity in the
same unit:** the EDA's power check adds 0.04 × 0.00504 to the same scaled returns on the same sessions and reads the same slope (`checks.py`, `_power_t`). The same
file's `ic_mean`, 0.0217 at the same t, is a rank correlation, a different unit, and is not comparable with 0.04. So 39% and 0.1% stand.

The checker's 38% uses the rounded 0.07. Costs are medians: the break-even of the equity ETFs against the real cost of the spec's 87 ETFs.

**What "not stopped" allows.** Under 10%: not run. At 10% or more: "not stopped", never "passes 10%". The card may queue; a screen still needs a clear pre-check and the lead's word; a final run on unseen years needs the owner's.
**Until the owner answers.** The line stays and nothing under it runs. The old tables may not feed a new decision (DX155), so no new number can be given and no trial is let through by one. No card stopped earlier is reopened, whatever the answer.

This is open question O3 of the charter draft (PR 360). The level of the line stays the owner's. `lead/prior.py` reads the planted tables today; it needs a change after the owner signs, as a goal of its own.

## 3. Shifted-signal placebos on real, untouched prices

*Part of O4 in the charter draft; DX156 does not settle it.*

The prices are real. Only *our signal* is moved, say by 300 days. If the moved signal earns as much, the timing had no value. Nothing about the market is
invented. But a moved signal was never a real signal, so cause and effect are cut on purpose.

| option | cost |
|---|---|
| A. Stop | we lose the simplest check of timing against plain exposure |
| **B (recommended). Allowed, shown only.** Every shift in order, no random draw. Never a gate, never a reason to pass | one more number to read; a reader may still lean on it |
| C. Allowed as a gate | it becomes a decision made on signals that never existed |

## 4. G127's prior: a plan, not to be run now

**On hold (lead, 2026-12-20):** it waits for the owner's answer on section 2. Two gaps the check found, both mine: the plan took the 1993-2021 stock-bond correlation (-0.23), while the frozen prior
assumes +0.3 for 1970-1992, so the modern number would lift the chance; and it leaned on a reference class that does not exist for a four-part book over 22 years. Both are corrected below.

The run itself is real data and changes nothing. Only the chance written before it came from made-up markets.

**Route F, formula (recommended).**
1. Inputs, all already written down: the papers' Sharpe ratios (plan.md section 5); the share that holds, 0.75, with 0.5 and 1.0 beside it; the stock-bond
   correlation **the frozen prior assumes, +0.3**, with the measured -0.23 beside it and never alone; the volatilities and other correlations of the four sleeves measured on 1993-2021 (second moments only; stocks and Treasury are saved in
   `results/measure.json`, the basket's and the trend sleeve's rows have to be measured the same way); the frozen code's own risk shares (34, 26, 31 and 9%).
2. Algebra gives the book's Sharpe ratio and its alpha over the equal mix and stocks, hence the expected t on 22 years.
3. The chance of alpha t of at least 1.96, PSR of at least 0.90 and a Sharpe of at least 0.30 together comes from a joint normal formula. Drawdown and the cost checks have none: named, left out.
4. The answer is an upper bound. It is read once, by the option the owner picks in section 2.

*Can tell:* what the papers' numbers imply, without a made-up path. *Cannot tell:* whether the papers' numbers held in 1970-1992.
*Not blind:* I know the simulated 12.3%. The method is fixed here, before the number exists.

**Route H, history.** Run the frozen book on 1993-2021.
- *Can tell:* whether our build earned the premia in years after the papers. One number on 29 years, good to about 0.19 in Sharpe ratio.
- *Cannot tell:* 1970-1992. High inflation, a bond bear and then a bond bull, 9 futures at the start: another world.
- *Harm:* the design is frozen, so the code is safe. The decision is not. If 1993-2021 looks bad we are tempted to drop the run, and if it looks good to trust it: choosing a test by a
  result. The frozen run already prints 1993-2005 beside the verdict, where it can do no harm.
- **Recommendation: do not run it before the verdict.** If the owner wants it, it is shown and never moves the prior.

**If route F lands under 10%** the line says no run. Only the owner can decide to run anyway; I would not change the share to get over the line.

**Waiting for:** the owner's answer on section 2. Route F would read second moments of 1993-2021 only, no mean and no day of 1970-1992.
