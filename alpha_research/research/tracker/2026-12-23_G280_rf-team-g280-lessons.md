### 2026-12-23 — G280: one record of the mistakes made and the lessons learned, and the page of the check of every experiment (workflow agent for the research lead)
- Why: the owner asked on 2026-12-23 for one summary of what was learned and which mistakes were made, as a record, after
  the check of every experiment.
- `alpha_research/research/lessons.yaml`: 20 kinds of mistake in six groups (real example with its number, what it
  touched, how it was found, what stops it now), 9 lessons about markets, each read against its card, 8 about how to work.
  Seven kinds have no check yet and the record says so.
- `knowledge/shared/lessons.py`: `check` and `page`. It is not wired into pre-commit.
- `knowledge/studies/2026-12-23_audit_all_experiments/`: the Chinese page, built from the record, one Chinese line per
  finding and the saved counts. 121 items checked, 109 recomputed, 76 findings; no card's recorded pass or fail changes;
  one reason is refuted (IDEA-111, the rule to leave Treasuries in a run, read on the day after). `fixes.yaml` is empty:
  the lead fills it as corrections merge.
- No trial, no look, no new read of returns. Two figures of the base book's worst months were recomputed from saved files.
- Findings whose numbers come from exchange files are told in words.
- Files: the above, `tests/unit/test_lessons.py`, `docs/guides/research_home_page.md`, `knowledge/studies/INDEX.md`
- Status: COMPLETE
