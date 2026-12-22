### 2026-12-22 — G271: the card page opens the computed notebook where a study keeps two (research lead)
- Found while checking IDEA-063 live after PR 450: the study keeps its first, hand-made `eda.ipynb` and the new
  `eda_walkthrough.ipynb`. The button 「在 JupyterLab 里打开笔记本」 opened the old one, and the file list called the old one the
  notebook that computes. The owner asked for notebooks that hold a real exploration.
- `outputs.notebook(folder, paths)` is now the one place that picks the file: with `explore_cells.py` the walkthrough if it
  exists, otherwise as before. The card page uses it, and so do the market explorations' notebook links (none of those was
  wrong: the first commit message says the findings library was, which is not so). The old notebook stays listed and says what it is.
- Today this changes the page of IDEA-063 only (checked on all card pages built from the branch: 48 open `eda.ipynb`, one the
  walkthrough). Eight other studies keep two notebooks, neither of them computed, so their link stays.
- Files: `alpha_research/research_pack/home/{outputs,page,findings_view}.py`, `tests/unit/test_eda_explore_notebook.py`,
  `docs/guides/research_home_page.md`
- Status: [COMPLETE]
