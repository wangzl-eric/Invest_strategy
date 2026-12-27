### 2026-12-27 — RF-TEAM: G293: the basket page takes a basket apart (拆开看这个篮子) (researcher session strategy-basket)
- What changed and why: on 2026-12-25 the owner asked whether a saved basket can be analysed further, and was promised
  that the page would show it. A closed fold under the basket now takes apart whatever basket is on the page: without
  each strategy in turn (去掉它以后, each gap in Sharpe with two errors), each calendar year beside 旧底仓 (每一年), the
  three deepest falls with each strategy's part in points that add up to the fall (最深的三次下跌), and the whole months
  in which SPY and IEF both lost money (股票和国债一起跌的月份). Descriptions only: nothing is chosen by them, no strategy
  was run again, no ledger row, no gate, no new curve. The fold is computed only while it is open (`?part=deep`), so
  ticking a strategy costs what it did while it is closed. The baskets with one strategy left out are not counted in
  看过几个篮子, and the page says so.
- How it was checked: unit tests with answers worked out by hand on made-up series for every kind of number; an
  independent recomputation of the four blocks on the saved series (all matched); two independent reads of how the
  numbers are said (17 problems in the first, all fixed: a row is marked only where the paper gap is 0.05 or more and,
  where whole shares are counted, they say the same; a book that may only be compared says so; the small print says
  what is paper); the second read found two more, both fixed: two tables 12 px wider than a 360 px phone, and the new
  note on the basket's row pushing its table past a phone's width; a third read before the pull request found eight,
  all fixed: the note on the basket's row now covers the whole-share column, the marks say 夏普, a month in the middle of
  which the funds' files stop is not counted, and five sentences in the guide, this file and the pull request; the page
  at 1440, 375 and 360 px in a browser of the session's own.
- Added after the lead's read of the draft: the sentence under 去掉它以后 names the first day every row uses and says that
  unticking a strategy may move the days (without a latest starter that is not in the pool, the basket may begin earlier
  and its numbers differ); the basket's own row says when its volatility is counted with monthly correlations. Both
  have hand-worked tests.
- Limits: the ± beside a gap in Sharpe is two errors from monthly returns. Another standard method (Jobson-Korkie with
  Memmel's correction) puts some gaps just beyond it back inside, so the page only says that a gap smaller than ± cannot
  be told from luck. The marks 夏普掉得最多 and 夏普反而更高 do not use the ±.
- Files: `alpha_research/portfolio/basket.py`, `alpha_research/research_pack/home/basket.py`,
  `tests/unit/test_basket.py`, `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE (pull request open, not merged)
