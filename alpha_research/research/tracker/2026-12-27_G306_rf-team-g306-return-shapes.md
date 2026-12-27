### 2026-12-27 — G306: 收益分布: /returns, the block on a card's page, Sharpe and correlation with the old base book (researcher session research lead)
- What changed or was discussed, and why: the owner asked by voice to see the return distribution of every strategy,
  since the t value rests on an assumption about daily returns. New module `alpha_research/portfolio/return_shape.py`
  (shape of a daily series, Newey-West t, red line at a two-sided 10% level, t after S&P 500, Sharpe and monthly
  correlation with the old base book) and the home page's `/returns` with a folded block on every card's page
  (`home/shapes.py`). Display only: no run, no trial, no verdict, gate, config or pool change; nothing simulated or
  resampled; every number computed when served; not in the friends' edition. Guide:
  `docs/guides/research_home_page.md` (收益分布).
- Files: `alpha_research/portfolio/return_shape.py`, `alpha_research/research_pack/home/shapes.py`,
  `alpha_research/research_pack/home/server.py`, `alpha_research/research_pack/home/page.py` (one argument),
  `tests/unit/test_return_shape.py`, `tests/unit/test_home_returns.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE on the branch; not pushed, no PR
