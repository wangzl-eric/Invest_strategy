<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, the go of 2026-12-20). Committed before its first run. -->
# Plan D: does our one tuned book depend on its tuning, in and out of sample?

A worked example for principle P4 of the charter draft (trust a plateau, not a spike; in sample beside out of sample) and a trial of the check proposed in
`overfitting.md`. Train sandbox (DX136): logged, not a trial. The recorded verdict of the book (FORCED; gates KILL) does not change, whatever comes out.

**Book.** `rp_trend_book_v1`, recorded run `d8cba4eb`, its own entrypoint, costs and cash. It earns stock, bond, credit, inflation and commodity premia; the trend gate cuts a holding
when its trend is down. If the gate catches real trends, speeds close to each other should earn close to the same. One speed standing alone would be luck.

**Data.** The run's own ETF prices and bill rate, 2004-01 to 2021-12-31. Nothing later is loaded. Read before: yes, all of it. Nothing reserved is touched.

**Not blind.** Known: the recorded Sharpe ratio (0.52 replay, 0.49 vectorized, to 2025-03), and that five other numbers of the book are flat (0.45 to 0.51). Not known: anything about the lookbacks.

## Settings, 17

| what moves | values |
|---|---|
| all trend lookbacks together (EWMAC 8, 16, 32, 64; breakout 20, 40, 80, 160, 320) | times 0.5, 0.6, 0.8, **1**, 1.2, 1.4, 2, rounded to whole days |
| `vol_window` (63) | times 0.6, 0.8, 1.2, 1.4 |
| `cov_window` (252) | times 0.6, 0.8, 1.2, 1.4 |
| structure | EWMAC only; breakout only |

## Check first, before any return is read

The setting times 1 must give the recorded run's weights: the same issue dates to 2021-12-31 and no weight further off than 0.002. If not, the example stops and I report that.

## Window

Slow lookbacks start later. All settings are read from the latest first holding day among the 17, taken from the weights, to 2021-12-31. Returns: the review's vectorized engine (the one its own
sensitivity table uses), its cost model, over bills. No minimum hold (DX144).

## Readings

1. **How flat?** For each of the three numbers: the lower of the two 20% neighbours' Sharpe ratios over the chosen one's; and the chosen one's lead over the neighbours' average in standard
   errors, $SE = \sqrt{2(1-\rho)/T}$, $\rho$ the daily correlation with the neighbours' average return. On the whole window, and on its first and second half beside each other.
2. **Does the ranking last?** Choose the best of the 17 on the start to 2009, 2012, 2015, 2018; score on the next three years. Rank correlation of the 17 in and out, the winner's place, and
   the winner's and the chosen setting's Sharpe ratio in and out. **Surface flat** = no setting differs from the chosen one by more than 2 SE on the whole window; then the ranking is noise and is not read.
3. **CSCV**, second number, shown: 8 equal blocks, all 70 halves; share of halves whose winner falls below the middle in the other half. With 17 equal settings this is about one half, so near one half says nothing.
4. **DSR**: our formula and the published one (spread of the tried Sharpe ratios), both with N = 17, side by side.

No resampling, no made-up returns, no p-value.

## Flags, as proposed, a trial of the rule and not a rule in force

- **Flag 1:** a 20% neighbour keeps less than half the Sharpe ratio, or changes sign (whole window).
- **Flag 2:** the chosen point leads by more than 2 SE **and** the in-sample winner lands below the middle in at least three of the four later periods.

If the book's own Sharpe ratio is under 0.2 on the window, the ratio in flag 1 is not read: half of almost nothing is noise.

## What I expect, and what would change the proposal

I expect a flat surface: neighbours hold nearly the same positions. Then reading 2 and CSCV cannot be read, and the example will show that for a book like this only reading 1 works. If so I
propose the check with reading 1 as the one that can raise a flag, and reading 2 shown only when the surface is not flat. If flag 1 or 2 is raised, I say so and change nothing in the book.

**Cannot tell:** whether the book will earn anything. Nor the choices that are not numbers (18 ETFs, five sleeves, the gate itself): those were made with these years in view.

**Output:** `plateau.py`, `results/plateau.json`, a Chinese page `overfitting_example.html`, and the proposal for the check in `overfitting.md`. No change to review code.

## Amendment 1, 2026-12-20, before any return was read

The first start stopped on an error while the weights were being built; the weights check had not run and no return was computed. The trend code holds Carver's scaling numbers only for the speeds he
printed (8, 16, 32, 64; breakout 20 to 320), so it refuses every 20% neighbour. **This is why nobody ever moved the lookbacks, beside the nested parameters.** The example fills the gaps by a straight line in logs between
the printed numbers, continued at the ends (EWMAC: 30 over the square root of the speed, within 0.1%; breakout 0.67 to 0.74). At the printed speeds nothing changes, so the weights check is untouched.
The change lives in `plateau.py` only.
