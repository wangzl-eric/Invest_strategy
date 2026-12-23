### 2026-12-23 — G277: a card without a run takes its cover from its own exploration (research lead)
- The owner (DX188): a new card must reach the home page by script, its cover included. Cards without a recorded run had words for a cover.
- The page now reads the main figure of the card's exploration: the first chart of its exploration page, else the page's first picture, else
  its notebooks. 38 of the 66 cards without a run have one; 28 have none to show (23 ideas nobody explored, IDEA-075, 079 to 082) and keep
  the words. Every such cover says 探索图，不是检验结果 and what it draws; nothing is recomputed.
- A made-up card is walked through four stages by commits and one ledger row only (card, plan, exploration, recorded test); the stage, cover,
  buttons, notebook and result appear without an edit to any list.
- 来源 names in red the cards whose Chinese reason no longer fits their record, which the commit hook misses when only the ledger moved
  (IDEA-049 on this day), and any page or notebook that could not be read.
- Files: `alpha_research/research_pack/home/{figures,gitsrc,page,pipeline,state}.py`, `docs/guides/research_home_page.md`,
  `tests/unit/{test_home_figures,test_research_home}.py`
- Status: COMPLETE
