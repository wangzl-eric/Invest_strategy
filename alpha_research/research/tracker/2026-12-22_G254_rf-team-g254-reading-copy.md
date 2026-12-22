### 2026-12-22 — G254: the notebooks show every saved result, and the reading copy follows main whatever the owner opened (research lead)
- Why: the owner asked on 2026-12-22 for every exploration's intermediate output and a notebook to step through. The
  notebooks of G232 did not deliver that. Found by running all 82 notebooks the home page links in a scratch copy and by
  opening them in a JupyterLab of the same version:
  - 15 of 41 left out saved result files: only `data/` was read, so everything in `results/` and other subfolders was
    missing, and two files with one name counted as one.
  - A result file with more than 12 tables was cut there without a word (51 of 103 JSON files). No curve was drawn for
    any of the 22 table files: pandas 3 reads text columns as their own type and the code asked for `object`.
  - Charts were saved as scripts. JupyterLab runs no script of a notebook made elsewhere, so they were blank there.
  - The reading copy JupyterLab serves had stopped at 10:07: the owner opened four notebooks, JupyterLab rewrote their
    metadata, and the update skipped a copy with any change.
- Now: every saved data file of the folder is in its notebook, whatever subfolder it sits in, and every value of the 114
  JSON files is in some table; what is over a limit is named with the command that shows it. Curves are drawn from table
  files (daily returns as their running sum, said in the title). Charts are saved as data: JupyterLab draws them at once
  and the home page adds the library when it serves the read-only view. All 41 notebooks were rebuilt from saved files;
  no check, look, screen or trial was run and no recorded number changed.
- The reading copy always follows main: a file the owner changed that main did not touch stays; one both changed is first
  saved beside it as `<name>_我的改动_<date>_<time>` and linked on the card's page; a notebook that was only opened needs
  no copy. A copy with commits of its own is left alone and named in red. Tried on an exact copy of the stuck folder
  against GitHub's main: it moved to the newest version and kept the owner's two untouched-by-main files as they were.
- Vendor terms: a table outside `data/` of a study whose `study.yaml` names an input from Databento or Cboe shows only
  its size, columns and dates in the saved public notebook, as the listed files do (G232, G236). JSON results are shown;
  none of them holds a day-by-day vendor series (checked over the 21 studies concerned).
- Checks: `home check --reports` now also names a notebook that leaves out a saved file or shows an older version of one.
  The pre-check of a trial (`eda check`) is unchanged. 18 new tests (two old ones replaced); all 41 notebooks run through as the owner would run
  them, none stops, 391 charts.
- Not done here: twelve research-pack notebooks stop when replayed today because data or code moved since; the recorded
  results stay. They are a goal of their own (G255).
- Files modified: `alpha_research/research_pack/home/{readclone,outputs,page,cli,server}.py`,
  `knowledge/shared/eda/{notebook,walkthrough,withheld,__main__}.py`, `scripts/run_research_lab.sh` (comments),
  `docs/guides/research_home_page.md`, `docs/plans/2026-11-19_eda_step_design.md`, `knowledge/studies/TEMPLATE.md`,
  `tests/unit/test_eda_walkthrough.py`, the walkthrough notebook of 41 study folders
- Status: COMPLETE
