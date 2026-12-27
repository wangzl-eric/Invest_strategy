### 2026-12-27 — G258: old exploration notebooks open and run again (builders and session land-g258)
- Old EDA notebooks repaired and rebuilt: the walkthrough of 39 of the 41 concluded study folders now starts with cells
  that compute from the lake, with parameters the reader can change; the saved study record stays below a divider.
  IDEA-074 and IDEA-075 are left out. Where a study's cells read exchange data they are saved without results.
- Description only: no look, screen or trial was run, no recorded number or verdict changed. A builder once ran the old
  stress-gate notebook including the display numbers of its recorded looks; no result uses them.
- Left for a follow-up: the dated correction of the curve-steepener check `level_neutral` (rates placed one day late),
  and two faults of the shared helpers in `knowledge/shared/eda/explore_nb.py` (bar labels, dates printed with a time).
- Files: `knowledge/studies/*/explore_cells.py` and the walkthrough notebook beside each;
  `tests/unit/test_eda_walkthrough.py` (the real-folder test runs the record cells only).
- Status: COMPLETE
