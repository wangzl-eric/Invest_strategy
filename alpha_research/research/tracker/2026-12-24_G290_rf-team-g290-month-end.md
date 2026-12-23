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

### 2026-12-24 — G290: IDEA-114 plan changed after an independent check held it, still before any data (researcher agent)
- Two panels read the card's own question without a count: P4's run length (a month against the next) is gone, and the overlap row now
  counts sessions from the dates. A test shuffles the months and asks that no descriptive panel moves.
- Each verdict has one fixed sentence for IDEA-070; the gap between the halves has its own t; a silent second look is no support; the
  pressure link is named as untested; two failure rows claim less; the looks refuse uncommitted code and check a recorded row.
- 68 tests on made-up series pass. No return of the factor was opened for this change.
- Files: `knowledge/studies/2026-12-23_eda_month-end-chasing/{eda_plan.md,checks.py,run_looks.py}`, `tests/unit/test_eda_idea114_checks.py`,
  `knowledge/reports/IDEAS.md` (*eda:* line), `alpha_research/research/card_reasons_zh.yaml`
- Status: COMPLETE

### 2026-12-24 — G290: IDEA-114 EDA run, both looks taken once, recommendation close (researcher agent)
- The lead released the plan's two looks; each was run once as written on `Mom` 1963-01 to 2000-12. Row 109: month-end slope minus
  mid-month slope +0.009 (t 0.15). Row 110: read in mid-month, completed month minus running month -0.148 (t -2.25; -0.02 and +0.12).
- By the plan's rule ("running month clearly better") the recommendation is close; the lead decides. For IDEA-070: "Carry-over follows
  recency." Its month-end gap has no support on independent years; its recorded result is unchanged and was not re-run.
- Untested: fund clients' flows after a completed month (no data in the lake); the market's part of the factor (reserved years).
- Post hoc, marked so in `eda.md`: distribution, decades, calendar months, same-month macro groups.
- Files: `knowledge/studies/2026-12-23_eda_month-end-chasing/` (eda.md, page, notebook, findings.yaml, study.yaml, saved looks),
  `knowledge/reports/IDEAS.md` (IDEA-114, one dated note at IDEA-070), `alpha_research/research/card_reasons_zh.yaml`
- Status: COMPLETE

### 2026-12-24 — G290: IDEA-114 second reading of the result: numbers agree, one reading corrected (reviewer agent)
- Both looks, the halves of the first and its declared cuts recomputed from the raw file with separate code: the same as ledger rows 109 and
  110 and `p7_detail.json`. No ledger row added. The plan's rule gives close, by one condition only (running month clearly better, t -2.25).
- Corrected in `eda.md` and on the page: the carry-over in the first four sessions was read as speaking against the client story. The plan had
  named those sessions as where client money would show, so it separates nothing. The verdict does not change.
- Page: the two reading days are defined before they are used, the first chart no longer claims to rule out the story's curve, wording simpler.
- Files: `knowledge/studies/2026-12-23_eda_month-end-chasing/{eda.md,build_page.py,page,eda.ipynb}`
- Status: COMPLETE

### 2026-12-24 — G290: IDEA-114 closed by the lead (research lead)

- Decision: close, by the plan's own rule. In mid-month the running month carries over to the rest of the month and the last completed one does not (difference −0.15, t −2.25,
  ledger row 110). That is recency; the calendar month adds nothing measurable (+0.009, t 0.15, row 109).
- Not settled: whether clients' money moves in the first days after a statement (no fund flows in the lake), and whether the second look holds in both halves (not declared, not computed).
- IDEA-070 keeps its recorded result and stays a pool candidate. Its month-end reading may no longer be called a finding.
- The three ideas of the failure review are not carded: weekly trading with a guessed payer, 90 wild months seen after the fact, and data the lake does not have.
- The direction page of the same day named this question third; it now says how it ended.
- Files: `knowledge/reports/IDEAS.md`, `alpha_research/research/card_reasons_zh.yaml`, the study folder (eda.md, study.yaml, page with the lead's box, notebook),
  `docs/plans/2026-12-24_research_direction/`
- Status: COMPLETE
