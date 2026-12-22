### 2026-12-23 — G274: episode pages kept on the Mac open from the card's backtest page (lead)
- IDEA-070's backtest page links to three day-by-day pages of its worst stretches. They are left out of git for their size and lie in the owner's reports folder. From the reports folder the links worked; from the card's button (`/repo/…`) they gave 404. Found after the merge of PR 459 by opening every link of the card.
- The home server now looks in the folder of the same name in the reports folder when a page is not in git. A scan of the 126 committed owner pages found no other dead link.
- Files: `alpha_research/research_pack/home/server.py`, `tests/unit/test_page_layer.py`, `docs/guides/research_home_page.md`.
- No number, verdict or page text changed.
- Status: COMPLETE
