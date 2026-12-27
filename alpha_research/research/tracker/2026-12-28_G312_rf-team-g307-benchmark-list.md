### 2026-12-28 — RF-TEAM G312: one list of benchmark lines for every growth chart (researcher session base-book)
- What changed: one list of benchmark lines (`knowledge/shared/benchmark_lines.yaml`: S&P 500, 60/40, Treasuries on;
  Nasdaq 100 and Dow off until their prices, dataset `benchmark_etf`, are signed off; `check` and `show` hold to that). The website adds those lines and two beta
  columns (to the real S&P 500, and with both at 10% volatility) to every shared growth chart while it sends a page.
  No saved file changes. The owner asked for it by voice on 27 and 28 December. Registry: M-253 IEF, M-254 QQQ,
  M-255 DIA. No trial, no new data. The goal was built as G307 and now has its own number, G312.
- After the plan: a line that does not cover a chart is said in words; the legend says 仅作对照; charts without the 10%
  switch are left byte for byte (the plan had given them the betas).
- Checked before hand-in, and repaired: the lines went away on the basket page as soon as another strategy was ticked
  (the page then fetches its results alone); there the line's end showed a key and not a name; the S&P 500 was grey
  beside the cards' own grey comparison and has its own colour now. Saved pages: 66 shared charts in 37 pages, 45 get
  lines, 47 the two betas, 7 only a note that the prices do not reach, 12 stay byte for byte.
- Files: `knowledge/shared/{benchmark_lines.py,benchmark_lines.yaml,book_chart.py}`,
  `alpha_research/research_pack/home/server.py`, `alpha_research/research/lineage/models.yaml`,
  `tests/unit/{test_benchmark_lines,test_home_friends,test_basket_page}.py`, `docs/guides/{benchmark_lines,research_home_page,model_lineage}.md`,
  `docs/repo_layout.md`, `docs/plans/2026-12-28_benchmark_lines_plan.md`
- Status: COMPLETE
