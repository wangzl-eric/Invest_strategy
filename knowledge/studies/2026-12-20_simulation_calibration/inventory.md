<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177). Read from the code, the saved runs, the ledgers and the study plans. Nothing in shared code was changed. -->
# Where made-up data or resampling enters today

**Kinds.** *Made-up*: markets drawn from a model. *Resampled*: real returns drawn again at random. *Shifted*: real prices untouched, our signal moved in time.
**Role.** *Decides*: a gate, a stop rule or a pre-trial line reads it. *Shown*: printed, nothing reads it. *Code check*: tests that the code is right.

**In short.** No recorded screen, condition test or formal review was decided by such a number. Two owner-signed lines were set with the help of one
(the gate values of rule sets 2 to 4, and every pass chance read against the pre-trial line). Some EDA cards were closed by one before any real look.

## A. Shared code

| # | where | what it does | kind | role | recorded verdicts that used it | real-data replacement |
|---|---|---|---|---|---|---|
| A1 | review: PSR, DSR, minimum length (`stats/sharpe_tests.py`, `minimum_backtest.py`) | formulas; no random draw in the code (checked) | none | decides | all reviews | none needed |
| A2 | review: Sharpe's 95% interval (`sharpe_confidence_interval`, 5,000 draws, blocks of 21 days) | interval around the Sharpe ratio, in `report.py`, `review_pack.py`, `native/analyzers.py` | resampled | shown | none | PSR's own standard error. On the 4 recorded runs the ends move by at most 0.05 (`results/closed_form.json`) |
| A3 | review: embargo check of the final run (`pipeline.py::_apply_embargo_check`) | the embargo years' Sharpe must lie inside A2's interval, else PASS becomes REVISE | resampled | **decides** | none: 0 final runs so far | the same formula interval. This is the only resampled number inside a gate |
| A4 | review: parameter sensitivity, cost stress, walk-forward segments, kill checks | reruns on the same real prices | none | kills decide, the rest is shown | all reviews | none needed (gaps: `overfitting.md`) |
| A5 | quick screen, conditional test, thesis fail test, P7 looks | Newey-West t, BH | none | decides | all 29 recorded screens and tests (2 PASS, 27 FAIL), 49 looks | none needed |
| A6 | screen gate values, rule sets 2 and 3 (UP-26, UP-29) | the values were compared on planted markets before the owner chose them | made-up | helped set a gate | under set 3 one screen: `auction_cycle_ts_idea074_rs3` (FAIL) | none exists for "how often does this gate pass a worthless signal". The values stay as signed; the next change needs other evidence |
| A7 | review rule set 4, length gate by tier (G124, DX131) | the rates shown to the owner came from resampled days of run `d8cba4eb` | resampled | helped set a gate | none yet | the formula for one gate; nothing for three gates together |
| A8 | `lead/prior.py`, the 10% line (DX130) | reads the pass chance of a screen off the planted tables | made-up | **decides** whether a trial may run | priors of IDEA-074 (0.325, 0.275), IDEA-075 (0.374, 0.376) | section 2 of `replacements.md` |
| A9 | placebo of a screen (`signals/diagnostics/placebo.py`) | time series: signal shifted; cross-section: scores permuted | shifted; resampled | shown | `auction_cycle_ts_idea074_rs3` only | shifts: option in `replacements.md` section 3. Permuted scores: stop |
| A10 | placebo of a review (`review/diagnostics.py`, 200 random rotations) | the book's weights moved in time | shifted | shown | none | same option; take all shifts in order, so nothing is random |
| A11 | random-sign bound of a family (`diagnostics/family.py`, RAS) | 10,000 random sign draws on real ICs | resampled | shown | none | BH and the trial count, both formulas |
| A12 | CPCV (`stats/cross_validation.py::cpcv_split`) | lists combinations of folds | none | **not used**: no caller outside tests | none | section 2 of `overfitting.md`. Its docstring says purged; the code does not purge |
| A13 | White's reality check, stationary bootstrap (`multiple_testing.py`) | resampled | resampled | not used | none | leave unused |
| A14 | ML tools (`afml/`: random side rotation, sequential bootstrap, power; `ml_deliverable/stats.py`: normal paths) | controls beside an ML result | made-up, resampled | shown, and a stop line in some ML studies (B8) | section B | an untouched real period and no-model baselines on the same real days |
| A15 | planted-market harness (`alpha_research/planted/`) and self-tests | finds errors in code with a known answer | made-up | code check, and A6, A8 | section A | keep for code checks only |
| A16 | dashboard Monte Carlo pages | portfolio paths | made-up | shown, outside research | none | not in this goal |

## B. Studies and priors

| # | where | the number | kind | did it decide? | what stands without it |
|---|---|---|---|---|---|
| B1 | G127, base book on 1970-1992 (`chances.py`) | pass chance 12.3% | made-up | **yes, not yet used**: it clears the 10% line; the run waits (DX154) | the owner's count and the frozen design. The chance needs a new source |
| B2 | IDEA-105, EDA rule | p 0.006, 0.019 without 2008 | resampled | yes: recommend spec | formula on the same months gives 0.014 and 0.029, under the same 0.10 line. Same answer |
| B3 | IDEA-105, prior | 5.8% | resampled | yes: no run | formula, one of the two legs: 9.7%, an upper bound. Same answer, closer to the line |
| B4 | IDEA-100, prior | 5.6% | none (formula) | yes: no run | stands |
| B5 | IDEA-102, hedge rule (DX148) | p 1.000 | resampled | yes: close | the mean itself is -1.22% a month, so any test fails. Same answer |
| B6 | IDEA-071, daily ETF timing | 0 of 20 worlds | made-up | **yes: closed, no real look** | **open.** Nothing real was read. The card should say "stopped by a simulation" |
| B7 | IDEA-076, 077 and 081, power at the prior | 13%, 18.5%, 0% (line 20%) | resampled with a planted effect | **yes: closed, no real look** | IDEA-077: no chain link held. IDEA-076: one of three held. IDEA-081: its prior is a loss after costs (-3 bp), so no test could pass. The links are real data; the power numbers are not |
| B8 | IDEA-093, tree model | pattern found in 12 of 100 planted worlds (line 50) | made-up | yes, for the model only | the card's close rests on real exits: 21 of 21 averages negative |
| B9 | G165, triple-barrier model | AUC against shuffled labels | resampled | a stop line, just cleared | the close rests on the real drawdowns |
| B10 | ladder rung R4 (G144) | 95th percentile of shuffled exposure | resampled | second condition | R4 also fails the first one: -1.4 SE. Same answer |
| B11 | G56, G36, G42-G44, IDEA-058 and 061 power reads | chance of a screen passing, by breadth | made-up | yes: IDEA-058 waits for breadth; some lenses were not tried | **open**, as B6. The breadth counts are real data |
| B12 | luck lines in sandboxes (G155, G156, G157, G160, G164) | best of N random signals | made-up | G155's negative reads it; elsewhere beside the result | the formula for the best of N (DSR's luck term) with the same N |
| B13 | afml studies, IDEA-092, 088 and 094, `base_book_components`, `train_bench`, `flat_2014_2018`, `two_scales_reread` | intervals, shuffled controls, shifted alarms | mixed | shown beside a real result | formula intervals; the verdicts were not re-read one by one |

## What I checked and what I did not

- A1 to A5: code read line by line, the trial ledger (5 rows, none a final run) and the 9 run folders on disk.
- B1 to B5: numbers recomputed here. B6 to B12: the study's plan and its recorded reason. B13: scripts' descriptions and recorded verdicts only.
- A search for random draws finds scripts in this repo only. A study that typed a simulated number by hand would be missed.
