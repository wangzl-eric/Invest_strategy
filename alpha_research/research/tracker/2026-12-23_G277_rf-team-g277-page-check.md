### 2026-12-23 — G277: three faults found by a check of every page of the research home page (研究主管)
- Why: the owner wants the page to fill itself and asked to make sure nothing is wrong with it (DX188). A script opened all 113 pages and 928
  local links (all answered) and measured every page at 375 px.
- GitHub list: the background service did not find `gh` (launchd gives it no Homebrew folder), and GitHub gave up on the list of 500 PRs with their
  files. The effort tab therefore left out 35 merged PRs, 18 of them research. The list is now asked for without files; the files are read once, only
  for PRs without their own merge commit on main (`home/github.py`).
- A notes file that nobody has written is no fault and no longer stands in red.
- The run id in the shared chart's title could not break: 19 of the first 94 card pages were 3 to 90 px too wide on a phone. After the fix none of the
  113 pages is.
- Files: `alpha_research/research_pack/home/{github,state}.py`, `knowledge/shared/book_chart.py`, `docs/guides/research_home_page.md`, tests
- Status: COMPLETE
