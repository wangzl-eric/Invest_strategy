### 2026-12-24 — G278: the basket page says why the study of the weightings shows another Sharpe ratio (researcher session strategy-basket)
- Follow-up of PR #464; the research lead asked for the line just before that PR was merged. G281's page shows another Sharpe ratio for the same pool, because the ratios it
  compares are by months and the basket counts days, as a card's cover does. Counted by days, its own series of the pool comes to the same two decimals as here. Both mix a
  small part of a strategy the same way.
- A result now says so in one sentence, with the pool's ratio over the same years both ways and a link to that page. The note on the method says which way the two differ, and
  what that page's words 底仓 and 一成风险 are here. No other number or word changed; no test run, no ledger row, no gate.
- Files: `alpha_research/portfolio/basket.py`, `alpha_research/research_pack/home/basket.py`, `docs/guides/research_home_page.md`,
  `docs/plans/2026-12-23_strategy_basket.md`, `tests/unit/{test_basket,test_basket_page}.py`
- Status: COMPLETE
