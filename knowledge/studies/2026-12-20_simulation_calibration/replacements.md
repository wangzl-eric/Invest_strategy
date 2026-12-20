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

| option | how | cost |
|---|---|---|
| **A (recommended)** | Formula, effect from an outside source with a discount written first. All checks that have a formula count together (joint normal). A check without one is named, and the number is then an **upper bound**: under 10% stops the trial; over 10% is written as "not stopped", never as "passes 10%". The real count above is printed beside it with its range and decides nothing | somewhat looser than today where a check has no formula: IDEA-105 reads 9.7% at most against 5.8%. The size of the discount stays a judgement, as today |
| B | As A, and the real count for that kind of idea must reach 10% too (my first recommendation, withdrawn) | stricter in words only: the one count we have is 2 of 23, which fits any true rate from 2% to 25% |
| C | No chance at all. State the years needed to see the written effect; run only if we have them | no false precision. At Sharpe 0.3, t = 2 and even odds that is 44 years, so almost nothing would run |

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
