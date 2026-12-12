# One standard for signals, conditioners and books (G121): DRAFT, audit half only

2026-12-12 · researcher afml-etf-meta · theme one-standard · owner decision DX126

> **Unfinished.** The audit below is checked against code and records. The single standard (section 5) is a sketch:
> its effect on the base book and on the last ten trials has **not** been computed. No gate, config or threshold is
> changed. The decision is the owner's.

## 1. What the audit says so far

Three kinds of object are judged by three different sets of questions, at different strictness. A worthless
conditioner passes about 7-11% of the time; a worthless signal or book passes about 1-3%. The base book is not treated
more harshly by intent: it is the only object whose trial count and sample length are asked to prove a Sharpe ratio.

| what | kind | made on | data to |
|---|---|---|---|
| rules and dates | read from code, config and git history | 2026-12-12 | - |
| recorded verdicts | re-read of the signal and experiment ledgers | 2026-12-12 | as recorded |
| false-pass rates, which check decides | re-read of saved SIMULATED studies (UP-8, UP-26, UP-29) | runs 2026-11-17 to 2026-12-07 | not real data |
| the single standard | design only, not run | not run | not run |

## 2. Which standard applied when

| from | what changed | source |
|---|---|---|
| 2026-06-12 | first review gates: PSR 0.90, DSR 0.95 for all, drawdown kill -30%, IS/OOS ratio 0.5 | first `factory_config.yaml` |
| 2026-10-01 | quick screen added (adjusted p at most 0.067, beat three baselines, half-life); DSR by tier (documented 0.80, novel 0.95); Sharpe kill 0.3 | EXECUTION_PLAN D10 |
| 2026-11-30 | EDA before a spec, data stop 2025-09-30 | DX42 |
| 2026-12-01 | 20% pass probability, as a scoreboard metric; screen and review rule set 2 | DX44, DX50/51 |
| 2026-12-08 | screen rule set 3 current (band, measured cost; same gates as set 2) | DX95 |
| 2026-12-12 | book rule A chosen, **not in force** (config PR not merged); the 20% line asked of the base book too | DX117, DX126 |

## 3. What the recorded verdicts were judged under

| object | recorded | rule set | verdicts | had a written pass probability |
|---|---|---|---|---|
| signal screens | 22 | 21 under set 1, none under set 2, 1 under set 3 | 1 PASS (ledger row 10), 21 FAIL | 1 (row 46: 0.275) |
| condition tests | 7 | none: conditions have no rule sets | 1 PASS (row 4), 6 FAIL | 1 (row 48: 0.35) |
| formal reviews in the ledger | 5 | all review set 1; none under set 2 | 3 NON_TRADABLE, 2 FORCED | 0 |
| EDA looks | 22 | counted trials, no verdict | - | - |

Five reviews of June 2026 predate the ledger (all REVISE). Still owed: the row-by-row table the brief asks for.

## 4. Double standards and numbers with two meanings

1. **False passes.** Simulated no-edge ideas pass the screen 1-3% (UP-26, UP-29), the condition test 7-11% (UP-8), the
   review 2.2% (20 of 897). The condition test has no baseline, no cost check and no non-overlapping check.
2. **The documented tier never takes effect.** The minimum-backtest-length check is hard-coded at 95% confidence and is
   not in the config. It is the DSR 0.95 test written as a length: the two disagree in 3 of 2,337 simulated reviews. At
   13 trials and 4,921 sessions DSR 0.80 needs a Sharpe of 0.62, DSR 0.95 needs 0.80, and the length check needs 0.80
   whatever the tier. The owner approved the tier on 2026-10-01.
3. **Ten review checks, three that decide.** In the same 2,337 simulated reviews (one trial each) the only check that
   failed was the spanning alpha 607 times, the IS/OOS ratio 202 times and drawdown 23 times. PSR, DSR, length, 2x cost,
   Sharpe 0.3 and 3x cost never decided alone. With many trials DSR and length would.
4. **The IS/OOS kill does not separate good from bad.** It fires on 29% of no-edge books and 30-38% of planted ones.
   G108's re-read shows it would also kill the 60/40, SPY and IEF.
5. **The bar for adding something new differs.** Alpha t above 0 (screen set 1), 1.645 (time-series screens, sets 2
   and 3), 1.96 (review), not asked (conditioner).
6. **Costs.** Twice the cost is a gate for a book, shown for a signal, absent for a conditioner.
7. **Trial counts.** The config's `n_trials_rule` is read by no code. A screen pads its family only to its own declared
   number, so one family's count falls as well as rises: `macro_regime` 12, 12, 16, 12, 8, 24; `balanced_6040` 12, then 4.
8. **20% means three things.** A metric in DX44 and in code; a note below about 30% in the pre-check; a condition for a
   trial slot in the lead's charter. `lead prior` cannot write one for a review.
9. **The 20% can be read off the wrong table.** For IDEA-075 the table gives 0.37 and the spec's own cost-aware
   simulation 0.00; for IDEA-074 under set 2, 0.33 against 0.01.
10. **10% means five things.** Target volatility, the halve-risk tier, the owner's drawdown line (DX108), the report
    scale, and the excess-drawdown allowance of review set 2. Drawdown limits are -30%, -20%, -15% and -10%.

## 5. Sketch of one standard (not tested)

Same steps for all: thesis, EDA, written prior with a pass probability of at least 0.20 **computed against the gates
that will judge it**, one run, gates. Four questions, with the object as a parameter:

| question | signal | conditioner | book |
|---|---|---|---|
| Is it real, after counting trials? | IC at the declared horizon | gated minus ungated | Sharpe over cash |
| Does it add to the simple alternative? | its three baseline books | the same book ungated, equal volatility | SPY, equal weight, 60/40, active pool |
| Does it survive twice the cost? | yes | yes | yes |
| Are its losses bearable? | shown | no deeper than ungated | no deeper than the 60/40, equal volatility |

Open choices for the owner: one confidence level for all or the documented tier honoured for all; one alpha bar (1.645
or 1.96); whether the IS/OOS ratio stays a kill; whether rule A is withdrawn.

## 6. Left to do

- The row-by-row verdict table (ledgers, `data/signal_runs/`, `data/backtest_runs/`).
- Test the sketch on the saved simulated studies: the same false-pass rate for each object, and its power.
- Re-read the last ten trials under it: ledger rows 48, 46 and 27 to 20, from saved daily returns, no new run.
- The base book: pass probability under the merged gates. The lead's bootstrap gives 7.9% at a true Sharpe of 0.50 and
  13 trials, and 39.3% with 10,732 sessions.
- Tracker entry, chart, pull request, report.

Counts in section 4 items 1 to 4: rows with `stage == "review"` in `results.jsonl` of the studies `up26_confirm_ts`,
`up26_confirm_xs` and `up26_confirm_ts_b10` (equal-weight drawdown reference, `n_trials` = 1).
