# Futures returns were dated on the publication day, Friday's on Sunday

**Conclusion.** CME publishes the final settle of a Friday session on Sunday afternoon (32,403 of 32,762 Fridays in the
lake). The shared function `continuous_returns` dated each daily return on that publication day, so Friday's return sat
on Sunday and never met Friday's ETF return. It now dates each return on its trading session and keeps the publication day
in a column. No return changed its size. No recorded screen, review or trial read these returns. Six studies did. Some of
their numbers move, by 1% at the median and by less than 5% in nine cases out of ten. Two check statuses flip. No
recommendation and no power read changes.

Example: ES gained 9.19% on Friday 2020-03-13. The old series put that return on Sunday 2020-03-15.

| what | kind | made on | data to |
|---|---|---|---|
| counts in the lake, 44 roots | new count | 2026-12-13 | 2025-09-30 |
| "recorded" columns | recorded EDA and study files | 2026-12-03 to 2026-12-12 | 2025-09-30 (G42: 2021-12-31) |
| "on sessions" columns | the same study code, run on the corrected dates; no trial, no predictive look | 2026-12-13 | as recorded |

## What was wrong

A futures settle has two dates: the session it belongs to, and the moment it was published. `build_continuous`
writes one row per publication day, which is the right index for the question "what was known on this day".
`continuous_returns` kept that index for returns, and a return has to meet the ETF return of the same session.

| 44 roots, 2010-06 to 2025-09-30 | count |
|---|---|
| rows | 163,679 |
| rows on a weekend | 33,194 (20.3%) |
| rows in another calendar month than their session | 2,256 |
| rows that repeat a session (return 0) | 1,516 |
| sessions | 162,163 |

Two effects, in plain words. A rolling window of 21 rows held fewer than 21 sessions when a session was repeated.
And a Friday futures return had no ETF return beside it: in a review of ES from 2015 to 2025-09, 518 of SPY's
2,702 closes had no futures row. By session 5 are missing, all Fridays whose ES settle came out only on Monday.

## An independent check of the fix

The EDA of IDEA-065 had built its own returns, straight from the settles of two sessions, and compared them with the shared
function on the days both hold the same contract (8 roots). It recorded 192 days more than 1 basis point
apart, each with a settle published after its session. With the fix there are none, over 22,359 comparable days instead
of 17,953.

## What moves

Each study's own code was run twice: as recorded, where it had to give every recorded number again, and on
session dates. Only the descriptive checks were run, never the counted predictive looks.

| study | numbers checked | move | largest change that matters |
|---|---|---|---|
| IDEA-058 skewness (G104) | 126 | 0 | it had already put returns on sessions |
| IDEA-061 hedging pressure (G103), checks | 81 | 14 | independent bets in training 7.96 → 8.01, over its line of 8: `twenty_roots_are_enough_bets` goes from undecided to holds |
| IDEA-061, baseline basket | 133 | 29 | monthly correlation with the 60/40 0.363 → 0.388; max drawdown −49.81% → −49.98% |
| IDEA-067 cross-asset carry, checks | 196 | 51 | pair correlation between roots, equity bear months minus other months, 0.048 → 0.055, over its line of 0.05: `equity_bear_joins_the_roots` goes from refuted to holds |
| IDEA-067, levers and two reports | 144 | 14 | third digit; the power table is unchanged |
| G56 breadth of the CME extension | 769 | 86 | 41 are session counts; the deciding number, 10.37 weekly bets against a line of 10.49, does not move |
| G42 power scout, the two futures lenses | shape and powers | see below | still no lens at 0.20 under both reads |

- **IDEA-061:** the power read does not change. It takes the table of 5.14 bets for both 7.96 and 8.01, because the
  next table needs 10.49: 0.059 for the screen, 0.125 for the conditional test.
- **IDEA-067:** the flipped row is a failure condition. The mechanism and the power read (0.175) do not use it.
- **G42:** pass probability under the calibrated read, 200 simulated worlds: lens L4 0.155 → 0.095, lens L5
  0.105 → 0.115. The intervals are about ±0.05, so this is mostly simulation noise.

## The ES realised volatility stored with the option features

`rv_21` counted 21 rows instead of 21 sessions. To 2025-09-30 it is wrong on 1,418 of 3,831 dates (37%), by
−1.1% on average. The premium `vrp` (implied minus realised) is then too high: mean 0.869 → 0.706 vol points, and
above 0 on 67.5% → 65.6% of dates. The function is fixed. **The stored file is not rebuilt**; that waits for the lead
(known issue IV-KI-1).

| study | numbers checked | move | status flips |
|---|---|---|---|
| IDEA-079 implied-vol carry | 267 | 76 | 0 |
| IDEA-080 Treasury variance premium | 380 | 5 | 0 |
| IDEA-081 front against back month | 174 | 32 | 0 |
| IDEA-082 straddle on release days | 185 | 0 | 0 |

## What was not run again

- **IDEA-079, looks 2 and 3** (both refuted) scored months by the stored `vrp`. A second run would be a new look. Only the
  score was compared, without any return: it moves in 55 of 137 months, by −0.19 vol points on average, and the timing
  call flips in 7 of 126 months.
- **IDEA-065's notebook** keeps the cross-check above as it was run. The card's own numbers never used the shared function.
- **G55** (the two-model ML study) uses `vrp` as one market-state feature. A second run needs a refit and another look at the
  seen data. The feature mattered little there: shuffling it raised the logistic model's out-of-sample log loss by 0.0048 and
  0.0047 (95% noise line 0.0025 and 0.0039), and the tree model's by no more than noise.

## Is a session date still point-in-time?

Yes, under the repo's rule that a decision made after session t fills at the next session. Of the 162,163 settles the series
use, one was published after the next ETF open: platinum, session 2015-09-25, published 2015-09-28 21:29 UTC. A settle that
came out only after the next session's is not used at all (212 sessions, below). Code that asks "what was known on this
day" keeps the publication day, in the column `available` and in `futures_curve`.

## Observed, not tested

- 334 sessions have no row, so the next return spans two sessions. In 122 of them, platinum and palladium with 61 each, the
  held contract is missing from the lake: the chain is stored four contracts deep, and on the front contract's last trading
  day the held one is the fifth (known issue FUT-KI-9). In the other 212 the settle came out too late.

Rebuild: `PYTHONPATH=. python knowledge/studies/2026-12-13_futures_session_dates/reread.py [step ...]` writes `reread.json`,
which lists every number that moves.
