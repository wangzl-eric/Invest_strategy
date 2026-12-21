### 2026-12-22 — G231: IDEA-113 EDA run: the S&P overnight, narrow by rule, close recommended (researcher session bond-state)
- On the lead's go, ran the EDA by the plan committed in 8135d085 (PR #410). Before any return was read, the
  plan's open-print rule was amended (§3a, 0edf8cc7) on the lead's decision of 2026-12-22: it would have dropped 12
  of P7-1's 17 years for opens equal to the previous close, which at the pre-2001 1/32 and 1/64 dollar ticks are real
  prints. Now only missing opens or opens outside the day's range drop a year (none did); the equal-open share is
  reported against the share the tick would give (2016 and 2017 flagged, 23 sessions, biasing against the night).
- Looks (signal ledger rows 90, 91, family flow_positioning): P7-1 1993-05 to 2009-12, the overnight book at equal
  vol minus the all-day hold, net 0.5 bp a side, +0.31% a month (t 0.91); P7-2 2010-2021 (seen) −0.31% (t −1.05).
  Gross 1993-2009 +8.5% a year (t 2.07), at the 2 bp floor −10.6%.
- Chain: the night beat the day (1990s night +20.2% a year, day +0.3%), but gap risk is not paid, and nights after
  attention-drawing days and after selloffs are lower; the 2001 reopening and March 2020 fail the 10% line beyond
  the hold. ES (another vendor) matches SPY's night at 0.997.
- Failure review: the gross edge shrank from 12.8% a year (1990s) to 5.6% (2000s) and 0.5% (2010-2021); equal vol
  needs about 1.8x leverage, so two fills cost 4-5% a year at 0.5 bp.
- Recommendation: narrow by the plan's §6 (positive at 0.5 bp, negative at 2 bp); my reading for the lead is close.
- Files: `knowledge/studies/2026-12-21_eda_overnight-sp/` (eda_plan.md §3a, overnightdata.py, checks.py,
  run_looks.py, run_panels.py, build_page.py, eda.md, eda_results.json, p7_looks.json, data/, overnight_sp_eda.html,
  study.yaml), `knowledge/reports/IDEAS.md` (IDEA-113 eda line), `knowledge/studies/INDEX.md`,
  `alpha_research/research/lineage/models.yaml` (M-197 to M-199).
- Status: COMPLETE (EDA); lead decision pending

### 2026-12-22 — G231: IDEA-113 lead decision close recorded (researcher session bond-state)
- The lead's decision (close, 2026-12-22; §3b row stays, disclosed as post hoc) written into eda.md §8 in the lead's
  words; the card's *eda:* line and study.yaml next_step say close. Card status unchanged (unvalidated).
- Files: eda.md, study.yaml, knowledge/reports/IDEAS.md
- Status: COMPLETE
