### 2026-12-22 — G238: Month-end P7 looks: Newey-West lag in rows (researcher session bond-state)
- `knowledge/shared/eda/predictive.py`: a P7 look passed its horizon in sessions as the Newey-West lag in rows, so
  month-end scores got a lag in months (21 or 63). The lag is now `nw_lag(horizon, scored dates, returns index)`;
  daily scores keep the old lag. A new look records `nw_lag` and `nw_lag_rule`.
- Re-read of the 65 recorded looks on their own inputs (no look run, no ledger write, no trial): 34 t values move,
  none changes sign, no verdict flips by its own rule; the open IDEA-110 and IDEA-111 recommendations read weaker.
  Screens (`signals/evaluate.py`) have the same trap for a month-end score series; none has occurred, not changed.
- Files: `knowledge/shared/eda/predictive.py`, `tests/unit/test_eda_look_lag.py`,
  `docs/plans/2026-11-19_eda_step_design.md`, `alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md`
- Status: IN PROGRESS (PR open; the change of statistic waits for the owner's word)
