### 2026-12-28 — G307: one list of benchmark lines for every growth chart (researcher session base-book)
- What changed: one list of benchmark lines (`knowledge/shared/benchmark_lines.yaml`: S&P 500, 60/40, Treasuries on;
  Nasdaq 100 and Dow off until their prices are ingested and signed off). The website adds those lines and two beta
  columns (to the real S&P 500, and with both at 10% volatility) to every shared growth chart while it sends a page.
  No saved file changes. The owner asked for it by voice on 27 and 28 December. Registry: M-253 IEF, M-254 QQQ,
  M-255 DIA. No trial, no new data.
- Files: `knowledge/shared/{benchmark_lines.py,benchmark_lines.yaml,book_chart.py}`,
  `alpha_research/research_pack/home/server.py`, `alpha_research/research/lineage/models.yaml`,
  `tests/unit/test_benchmark_lines.py`, `docs/guides/{benchmark_lines,research_home_page,model_lineage}.md`,
  `docs/repo_layout.md`, `docs/plans/2026-12-28_benchmark_lines_plan.md`
- Status: IN PROGRESS
