### 2026-12-27 — G311: Every recorded backtest once more with today's method (researcher session research lead (Sonnet))
- What changed or was discussed, and why: the owner asked for every earlier backtest to be run again, so that old
  results stand on one method. New command `python -m alpha_research.research_pack rerun-all`: the list comes from
  the signal ledger and the saved review folders (read-only); each test gets recorded / again under its recorded rule
  set / now under the current sets; one JSON per test, resumable, writes only under `--out`, records nothing. Rules,
  specs, verdicts and `rerun` are unchanged. The complete run has not been started.
- Files: `alpha_research/research_pack/{rerun_all.py,__main__.py}`, `tests/unit/test_g311_rerun_all.py`,
  `docs/guides/{strategy_pool_workflow.md,research_pack.md}`, `.gitignore` (`data/rerun_all/`)
- Trial on three recorded tests (one early screen, one conditional test, the newest review): verdicts did not change
  under the current rule sets; screen and conditional test gave back every recorded number; the review did not (31
  numbers: the recorded run came before later engine changes, and the engine's own `replay_review` gives the same
  new numbers as this command; cause not traced). The main checkout's ledger database and record folders were
  unchanged. The screen's "G300 rules only" variant matches G300's saved table to 4 decimals.
- Status: IN PROGRESS (complete run and the owner's page are the next steps)

### 2026-12-28 — G311: Repairs to rerun-all after a second person's review (researcher session, Sonnet)
- What changed, and why: the review found that the command could word a record or a change wrongly. A review's
  recorded verdict now stands beside its gate verdict, and the engine's limits apply to again and now. The now
  column holds no verdict word. It is comparable only when the saved data give the record back. Keys that only the
  recorded screen writes are no longer counted as differences. The summary counts only current results. An --out
  inside the record is refused. Found while repairing: a review with no stages saved positions that already carry
  the execution delay, and the command delayed them a second time; fixed.
- Files: `alpha_research/research_pack/rerun_all.py`, `tests/unit/{test_g311_rerun_all.py,
  test_g311_rerun_all_review.py}`, `docs/guides/strategy_pool_workflow.md`
- The complete run has not been started.
- Status: IN PROGRESS

### 2026-12-28 — G311: Why old numbers move, and which rule changes an outcome (workflow agent, Opus)
- What changed: the complete run is done (37 tests, nothing recorded). 29 tests gave every compared number back. Of the 8
  others, 3 moved because a data series is now used later (no value revised), 3 because the engine changed, 2 by rounding.
  Each cause was tested by putting the old piece back; two June 2026 runs keep a small unexplained part.
- 7 tests would come out differently under today's rules; the rule is named for each. No verdict, card or spec changes.
- Known and not repaired: the rerun command compares a review with a different pool run than the review used.
- Files: `knowledge/studies/2026-12-27_rerun_all/` (causes.yaml, counts.json, count.py, load_causes.py, study.yaml),
  `knowledge/studies/INDEX.md`, `tests/unit/test_g311_rerun_causes.py`
- Status: IN PROGRESS (the owner's page is the next step)

### 2026-12-28 — G311: Two repairs to rerun-all: today's universe rules and the pool run of a review (workflow agent, Sonnet)
- What changed, and why: a review's `now` column kept the old universe version, so a minimum holding rule that has been
  withdrawn still applied; it now takes universe rules 2, under which three early reviews move and one loses its label
  outside the gates. The alpha test of a review used the last earlier pool run instead of the one its record names; fixed,
  and `dbc75d7c` is now comparable. All 37 tests were run again: the screens and conditional tests keep every number.
  23 of 31 of them hold an ETF short in the recorded book (counted beside the columns, not a gate). The note "not
  repaired" in the entry above is superseded.
- Files: `alpha_research/research_pack/rerun_all.py`, `tests/unit/test_g311_rerun_{all,all_review,causes}.py`,
  `knowledge/studies/2026-12-27_rerun_all/{causes.yaml,counts.json,count.py}`, `docs/guides/strategy_pool_workflow.md`
- Status: IN PROGRESS (the owner's page is the next step)

### 2026-12-28 — G311: The owner's page of the rerun (workflow agent, Sonnet)
- What changed, and why: the owner's Chinese page, built by a script from the result files and the causes file:
  conclusion, one row per test, why numbers moved, which gate stops most tests today, what it says about the method and
  how to run it again. Of a test on licensed prices it shows the name and the outcome words only. Nothing recorded
  changes. The second reader's record is not written yet.
- Files: `knowledge/studies/2026-12-27_rerun_all/{build_page.py,rows.json,causes.yaml,study.yaml}` and the page,
  `knowledge/studies/INDEX.md`, `alpha_research/research/page_kinds.yaml`, `tests/unit/test_g311_rerun_page.py`,
  `docs/guides/strategy_pool_workflow.md`
- Status: IN PROGRESS (second reader, push and PR are the next steps)

### 2026-12-28 — G311: Repairs to the owner's page after the second person's read (workflow agent, Sonnet)
- What changed, and why: the page now says that the June review's recomputed number covers 13 more years, that its two
  other numbers deduct no cash interest, what the improvement gate really asks, what was left out of the rerun, that
  IDEA-067 is closed, that IDEA-070 stays the owner's pool pick, and why IDEA-006 changes sign. Every row without
  licensed data shows its drawdown at 10% volatility. Counts by gate no longer include the tests on licensed data.
- Files: `knowledge/studies/2026-12-27_rerun_all/` (build_page.py, rows.json, causes.yaml, counts.json, count.py,
  load_causes.py, study.yaml, second_reader.yaml and the page), `tests/unit/test_g311_rerun_{page,causes}.py`,
  `docs/guides/strategy_pool_workflow.md`
- The second reader's answers are recorded in `second_reader.yaml`. The reader read the page before these repairs;
  nobody but the repairing agent has read the rebuilt page.
- Status: IN PROGRESS (push and PR are the next steps)

### 2026-12-28 — RF-TEAM G311: the lead's look, and a program behind the June steps (研究主管)
- The lead compared every row of both tables with the result files by a separate program (37 of 37) and put a box on the
  page. The seven steps of the June 2026 review and the split of its longer history stood in `causes.yaml` as typed
  numbers; `june_steps.py` now computes them with the repo's engine (`june_steps.json`), and a unit test keeps both equal
  (DX204). All numbers came back as written.
- Files: `knowledge/studies/2026-12-27_rerun_all/{june_steps.py,june_steps.json,causes.yaml,second_reader.yaml}` and the
  page's box, `tests/unit/test_g311_rerun_causes.py`
- Status: [COMPLETE]
