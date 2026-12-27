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
- Repaired after two readers who did not write the page: the t after S&P 500 of an open-to-open book is now read
  against S&P 500 from open to open (the close-to-close day had moved many of them, some across the red line or
  zero; the plan did not name the clock, so the lead should confirm it); days aside now come from the positions each
  run saved or that rebuild to its saved turnover; the deepest losses are read at -3% as well as -2%; wordings,
  page order, phone layout; tests that read where the pictures stand.
- Status: COMPLETE on the branch; not pushed, no PR

### 2026-12-27 — G306: last repairs on the research lead's decisions (researcher session research lead)
- What changed, and why: the sentence on large losses reads -3% and -4% as well as -2%, so that it no longer says
  "about as many" where the deepest days are far more than the bell curve's; the deepest such count is printed beside
  the others. All books were checked by script: beyond that sentence, one picture title changed. Wordings: 平均在亏 for
  a mean past the left line; the line about the left side says that no line is drawn there; the t after the market says
  that S&P 500 is taken on the book's own clock (the clock stays as built). A book without saved positions says so in
  its block. 通过 is marked only on the book that can be held, by the basket page's own rule (`basket.Item.held`).
- Days aside compared with `alpha_research/portfolio/held.py` for every book: where held.py proves a book, the counts
  agree day by day, except IDEA-051, whose saved run has a known fault and whose curve the page reads from the study's
  corrected days. held.py cannot prove the books the page already calls without saved positions. No code change.
- main merged again (the basket page's files).
- Files: `alpha_research/portfolio/return_shape.py`, `alpha_research/research_pack/home/shapes.py`,
  `tests/unit/test_return_shape.py`, `tests/unit/test_home_returns.py`, `docs/guides/research_home_page.md`
- After the last second reading: a count of big losses 37% to 60% above the bell curve's now reads 多一些 and no longer 差不多 (five long-only books); on `/returns` the long-short curve of IDEA-070 carries 只能比较 and is not counted under 通过.
- The head of 卡片 links to `/returns` (a page without a way to it is not found); the friends' edition builds its own head and
  has no such link.
- Status: COMPLETE on the branch; not pushed, no PR
