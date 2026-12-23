### 2026-12-24 — G287: a card's cover, its report button and the word 通过 say one thing (research lead)
- Why: IDEA-037's cover drew the formal review of 2026-11-04 (run d8cba4eb), but its button 回测报告 opened the screen of another
  book, which had failed on 2026-10-24. Of the 28 cards with a cover it was the only one. And 通过 stood beside "the formal review
  is not finished", which reads as a contradiction: 通过 means the card may go into the strategy pool, the review before paper
  trading is another step.
- No run was repeated, no trial or look was made, and no verdict, gate, pool state or lead's box was changed. Every number is copied
  from the files the review saved.
- **A formal review gets its own page, written by code** (`home/zh_front.py` `review_front`, `home/review_data.py`, `home/mdhtml.py`):
  the answer, what was missed, the chart of the card's cover (one function, `curves.chart`), every gate and stop line with what it
  asks, costs, parameters, sub-periods, the original report in the fold. `research_pack build` makes it for a review whose run is in the
  lineage registry. Its numbers are committed beside the report in two small files, so CI can tell whether the page is up to date.
- **The button follows the cover** (`home/reports.py` `follow`). The other pages stay under 相关页面 with the day and result of their test.
  Three recorded tests of IDEA-037 had no page and were not listed at all; they have one now (two failed, and the condition test).
- **The check** (`home check --reports`, pre-commit): a cover and a button of two runs, and a registered review without a page, are
  problems. The first needs the shared ledger and is skipped with a note without one.
- **The wording** (`pipeline.pass_note`): under 通过, one sentence from the pool state and the verdict, on the tile, the card's page and the
  friends' edition. FORCED reads 正式评审没过关 instead of 评审没做完. IDEA-037's Chinese reason names what was missed.
- **After an independent check, the same day.** The review page's answer now says that a stop line was hit and that the rule then is to
  give up or redo (the record's gates alone say KILL); before, it read as if the gaps could be filled. It names the cause of CPER's
  four odd days (two bad prints, data tracker ETF-KI-2 and ETF-KI-7), says that the drawdown rule never acted and why the chart falls
  deeper, and how the book relates to the card. The sentence under 通过 counts the gates missed (3 of 10) and not only the skipped
  check. The dated notes of four screen reports (IDEA-037, 048, 051, 053) stand in their Chinese part now, with a test: on IDEA-037's
  switch the gain in the worst months is about zero at equal stock exposure. `home check --reports` says when a ledger is empty and
  names a `card_reports.yaml` line the button passes over.
- Left for another item: the 往来 list of a card shows no formal review (its source reads the signal ledger and the trackers).
- Not done: three recorded reviews have no page because their runs are not in the lineage registry (rp_trend_book_v1 cc1feaca,
  sector_rotation_v1 dbc75d7c, vol_conditioned_reversal_v1 20d2ae78). None is on a card's cover.
- The lead's own look (2026-12-24): the review page gives the width of the Sharpe ratio by formula, no longer the record's resampled
  interval (DX156); 为什么过 on card 037 says that the switch lost less in bad months mostly by holding fewer shares, as its
  report found. The words come from a new optional key `how` in `card_reasons_zh.yaml` (at most 14 characters).
- Files: `alpha_research/research_pack/home/{cli,curves,friends,mdhtml,page,pipeline,records,reports,review_data,state,zh_front}.py`, the four
  new pages, three older screen pages (IDEA-048, 051, 053: one line each), `card_reasons_zh.yaml`, tests `test_card_reports.py`, `test_home_zh_front.py`, `test_research_home.py`. Docs updated:
  `docs/guides/research_home_page.md`, `docs/guides/strategy_pool_workflow.md`.
- Status: COMPLETE
