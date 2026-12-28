<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G183). Committed before the tool was written and before any new number. -->
# Plan: parameter sensitivity, in sample beside out of sample, as a tool that only shows (G183)

Principle 4 of the methodology charter (accepted by the owner 2026-12-20, DX158): trust a plateau, not a spike. This builds its missing check from the revised proposal in
`../2026-12-20_simulation_calibration/overfitting.md`, section 6, and reads it in full on two recorded books.

**What it is not.** Not a gate, not an input of any verdict, not a trial. Whether a lit flag blocks a final run is the owner's open choice. It changes no review output, artifact hash, spec hash
or verdict. Train sandbox (DX136): logged, nothing after 2021-12-31 is loaded.

## The read

1. **Grid.** Every number in the manifest's `params`, nested ones included, one at a time, at 0.5, 0.8, 1, 1.2 and 2 times. Found by walking the parameters, so **nobody chooses which numbers to leave out**.
   Whole numbers are rounded and stay at least 1; a list moves as one; zeros, switches and words are listed as not moved. Numbers that are one idea can be moved together, if the plan says so before the run.
   A moved setting that cannot run is listed as refused and the read is then *incomplete*, never "not lit". A setting held at a limit (same weights as another step) is marked.
2. **Same days.** All settings are read from the latest first holding day among them to 2021-12-31.
3. **Table, whole window and its two halves beside each other.** Per number: the four Sharpe ratios (over bills, after the review's own costs), the share of the chosen one kept by the worst,
   the daily correlation with the chosen setting, the difference and its standard error, $SE = \sqrt{2(1-\rho)/T}$, $\rho$ that correlation, $T$ years.
4. **Choose, then score.** Choose the best of all settings on the years to 2009, 2012, 2015 and 2018; score on the next three. A fold needs at least three years to choose on. Shown: winner in and out, chosen in
   and out, the winner's later place, the rank correlation.
5. **CSCV,** second number: 8 equal blocks of real days, all 70 halves; share of halves whose winner lands below the middle of the other half. Shown.
6. **DSR,** ours and the published one, N = the number of different settings. Shown.
7. **One flag line:** *lit* when a moved number keeps less than half the chosen Sharpe ratio or changes its sign, on the whole window. *Not readable* when the chosen Sharpe ratio is under 0.2: half of almost nothing is noise.

**One thing added to the proposal, shown only and never part of the flag: the book's own part.** A book that is always long stocks keeps the market's Sharpe ratio whatever its numbers do, so its flag can hardly light.
So beside each Sharpe ratio stands the appraisal ratio: yearly mean of the book's excess return that is left after its beta to the equal-weight basket of its own universe (the review's baseline), over that remainder's
volatility. Beta and remainder from the same days. I know this matters before the run: the second book's recorded Sharpe ratio is 0.75 and its basket's 0.71.

## The two books

| | first | second |
|---|---|---|
| book | `rp_trend_book_v1`, run `d8cba4eb` (FORCED; gates KILL) | `sector_rotation_v1`, run `dbc75d7c` (NON_TRADABLE; drawdown kill) |
| what it earns | stock, bond, credit, inflation and commodity premia, cut when the trend is down | the stock market, plus a bet that sectors that rose keep rising and that the macro state tilts them |
| moved | `vol_target`, `gross_max`, `vol_window`, `cov_window`, `max_weight`, gate `cap`, gate `vol_span`, the nine trend lookbacks **together**, and the three drawdown rules: 11 numbers, 45 settings | `mom_lookback`, `mom_skip`, `rs_lookback`, `macro_window`, `tilt_scale`, `max_weight`: 6 numbers, 25 settings |
| data from | 2004-01 | 2012-01 (the manifest's start) |

**Why this second book.** Four books exist. `base_book_v1` was never run and holds the first book inside it. `vol_conditioned_reversal_v1` has a recorded Sharpe ratio of -0.30, so the flag would be *not readable* and
the run would teach nothing about it. `sector_rotation_v1` shares no signal code, asset class, rebalance code or cost model with the first book (recorded correlation of the two: 0.32 at most) and has a Sharpe ratio to lose.

**Reservations.** `RESERVATIONS.yaml` holds 1970-1992 stocks, Treasuries and commodities, 1926-1962 stocks, 1972-2009 currencies and 2022-2024 commodity futures. Both books read US-listed ETFs from 2004 and 2012, the
bill rate, and for the second the yield curve, CPI and credit spread from 2012. No overlap.

**Not blind.** Known: PR 363's 17 settings of the first book (0.52 to 0.66); the review's own table of the second book to 2025-03 at 0.6 to 1.4 times (0.73 to 0.76, flat). Not known: half and double on anything but the trend lookbacks;
the second book's halves, folds and own part.

## Check before any return is read

The setting times 1 must give the recorded run's weights on every day to 2021-12-31, no weight further off than 0.002 (plan D's tolerance). If not, the read of that book stops and I report that.

## The shared code

- `alpha_research/signals/library/trend.py` holds Carver's scaling numbers for his printed speeds only and refuses others. `allocator_book`, `composite`, the signal screens and the condition tests all run through it.
- The review's `_param_sensitivity` moves outermost numbers only. Every review runs through it.

**Neither file is edited, nor any other existing code.** The tool is a new module with its own command. It calls the recorded entrypoint with other parameters, and fills the gaps between Carver's numbers inside its own worker process,
only while it runs: a straight line in logs through the two nearest printed speeds, continued at the ends, and the printed numbers untouched (as in plan D, amendment 1). Proof: the branch's diff touches no existing code file; a test that the trend code
still refuses other speeds after the tool ran and that the printed table is the same object; and the weights check above on both books.

## What I expect, and what it would mean

- First book: flat. Half and double on the two windows moves the Sharpe ratio by less than 0.1.
- Second book: flag not lit, because the market carries it, and an own part near zero that jumps around. If so, **the flag says nothing about this book's signal** and the page must say so in plain words.
- If a flag lights, I say so and change nothing in the book.

**Cannot tell:** whether either book will earn; whether the choices that are not numbers (markets, sleeves, monthly, the gate itself) were lucky; and, with two books, how often the flag rings on books that go on to fail.

**Output.** Tool `alpha_research/review/param_read.py` with tests and a guide; `results/<book>.json` and daily files here; one Chinese page. The episode review is added only if a new return series is drawn on the page.

## Amendment 1, 2026-12-20, before any weight or return of the second book was computed

The first start of the second book stopped at loading: **the high-yield spread (`BAMLH0A0HYM2`) has no day before 2023-10-17 in our data** (data ledger, known issue FRED-KI-1: FRED serves about three years only). I wrote above that it is read from 2012;
that was wrong. The recorded run had the same gap: its code skips a macro rule without data, so its credit tilt never worked in these years. Nothing is put in its place. The tool now goes on with an empty declared series **only if**
the recorded run's weights come back, and names the series in its output. The bill rate can never be missing. So what is read is the book as it ran: momentum, the yield curve and inflation tilts, no credit tilt.
The first book had run before this was written; its result is not affected (no declared series).

*Order, stated as it happened:* this amendment was written before the second book ran (20:47), but the commit was refused by a hook (study index out of date) and I did not see it until after the run. So for the second book the git history cannot prove
the order; no reading rule, grid or window was changed by the amendment or after the run.

## Correction, 2026-12-21 (independent check G192)

Point 1 of the grid says nobody chooses which numbers to leave out. That holds for the manifest's numbers only: numbers written in the code are left out by the way the tool works. The page and the guide now name them.

## Added after the two reads (post hoc, shown only)

The tool also prints what the equal-weight basket, no strategy at all, keeps of the book's Sharpe ratio (0.38 of 0.62, and 0.82 of 0.85). Both numbers were already in the first output; the flag, its line and every other number are unchanged.
The page shows the second book's return curve beside its basket, so its three deepest drawdowns to 2021 are reviewed too (event-study module, a re-read of run `dbc75d7c`).
