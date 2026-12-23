### 2026-12-23 — G280: the corrections of the check of every experiment, closed out (researcher session audit-closure)
- What changed, and why: the check of every experiment (`knowledge/studies/2026-12-23_audit_all_experiments/`) left 76
  findings; a second reading found old numbers and sentences still standing next to the corrections. They are now corrected
  in the source and in the page made from it. Words and numbers only: no screen, condition test, review, counted look or
  new return was run, no card status or lead decision was changed, no gate, pre-check or audit code was touched.
- State of the 76, one Chinese line each in `fixes.yaml` and on the page: 62 corrected; 6 wait for the owner (A02-1, A03-2,
  A09-1, A09-3, A09-4: a new set of screen rules; A07-8: the equal-weight baseline of every review); 8 open (A04-1, A04-6,
  A05-2, A06-6, A08-1, A08-2: a new decision of the lead; A09-6: the release dates of the weekly currency series in
  `quant_data/pit.py`, shared by every study, to be measured first; A06-7: `commodity_curves.html` still lacks the sign-off
  note, because the book-chart check refuses any change to a page of the old chart format and it cannot be rebuilt yet; the
  note is in its builder, plan and `study.yaml`).
- Template words changed, for new reports: a half-life of 0 prints "not defined (IC not positive)"; the regime rows say
  "own volatility above / below its past median"; Sharpe and Sortino in the review report say whether cash is included;
  the later segments of a fixed rule are no longer called out-of-sample; the EDA table heads the refuted failure rows with
  "read each row for which way it was asked". The Sortino calculation itself is unchanged.
- Lineage: a new status `not_run` ("只有设计，没有跑过"), used by M-011, which was marked rejected but never run.
- Not done, on purpose: comments in `alpha_research/review/pipeline.py` that still say out-of-sample; saved review reports
  under `data/backtest_runs/` were not printed again; the saved run of the Treasury butterfly keeps its doubled spread cost,
  with the note beside it; the pages of `2026-12-04_afml_walkthrough` are pinned byte for byte (G51e) and that of
  `2026-12-04_afml_features` has an old-format chart, so the note on what they lack stays in `report.md` and `study.yaml`.
- Files: `knowledge/reports/IDEAS.md`, `alpha_research/research/{card_reasons_zh,lessons}.yaml`,
  `alpha_research/research/lineage/models.yaml`, reports, memos and pages under `alpha_research/research/` and
  `knowledge/studies/` with their notebooks, `alpha_research/{research_pack,signals,backtests/reporting,lineage}/`,
  `knowledge/shared/eda/report.py`
- Docs updated: `docs/guides/{model_lineage,portfolio_construction,backtest_output_reference}.md`,
  `alpha_research/research/RESEARCH_PHILOSOPHY.md`
- Status: COMPLETE
