### 2026-12-22 — G260: a notebook the owner can run for each market exploration (researcher session bond-state)
- What: the three market explorations of 2026-12-22 (US Treasuries, S&P volatility, fixed tilt or changes) each got
  `explore_cells.py` and the `eda.ipynb` built from it: parameters on top, first the picture, then the numbers. They read
  the lake or the saved runs, never the page's JSON. No screen, no trial, no counted look, no verdict.
- The S&P notebook is committed without outputs (its page rests on CME data). The fixed-tilt notebook leaves out the
  books of the two cards whose signals read futures curves.
- Against the pages: Treasuries match to rounding except the stock-bond correlation by CPI band (the page read CPI from
  1992, the notebook from 1993 under the date guard; with CPI from 1992 the cell reproduces the page). S&P and
  fixed-tilt numbers match.
- Also: `eda notebook` builds a folder that has cells and no `eda.md`; the home page and the findings page link each
  notebook (动手版); `study_registry check` asks an exploration dated 2026-12-23 or later for the two files.
- Files: `knowledge/studies/2026-12-22_*/{explore_cells.py,eda.ipynb}`, `knowledge/shared/eda/{notebook,walkthrough}.py`,
  `knowledge/shared/study_registry.py`, `alpha_research/research_pack/home/findings_view.py`,
  `knowledge/studies/TEMPLATE.md`, `docs/guides/research_home_page.md`, three unit-test files.
- Status: COMPLETE (waits for the lead's check)
