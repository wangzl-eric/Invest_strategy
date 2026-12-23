### 2026-12-24 — G290: IDEA-114 plan repaired before any data, code tested on made-up series (researcher session explore-month-end)
- The lead reviewed the plan of IDEA-114 before any data. Four repairs: the story predicts a whole curve by sessions left in the month
  (1 at month-end, one half in mid-month, about 0.6 with 15 and 16 left), so the days where IDEA-070 was lowest are a declared group and
  their slope must be above zero; going on needs t 1.65, a mid-month slope that is not negative and the second look's support; the
  effect must stand in 1982-2000 and be larger there than in 1963-1981; a yes answers one question about IDEA-070 and is not a trade.
- `checks.py` holds the descriptive checks, the arithmetic of both looks and the decision rule; `run_looks.py` the two looks, not run.
  Tested on made-up series only: with the story true by construction the estimator returns the curve; with plain recency it is flat.
- No return of the factor was opened, no look run, the signal ledger is unchanged.
- Files: `knowledge/studies/2026-12-23_eda_month-end-chasing/`, `tests/unit/test_eda_idea114_checks.py`, `knowledge/reports/IDEAS.md` (*eda:* line)
- Status: COMPLETE
