### 2026-12-23 — G283: friends' edition of the research home page (researcher session friends-builder)
- What: `research_pack home export <folder>` writes a static friends' edition of the home page (strategy cards, their
  committed exploration and backtest pages, findings, principles). Nothing of the owner or the team, nothing computed
  from paid exchange data, no page that draws the volatility index day by day, and a check over every written file
  (exit 1). The command uploads nothing; showing and hosting the folder wait for the owner. No trial, no backtest.
- Files: `alpha_research/research_pack/home/friends.py` (new), small hooks in `home/page.py` (`Links.no_page`) and
  `home/cli.py` (`export`), `tests/unit/test_home_friends.py`, `docs/guides/research_home_page.md`.
- Later the same day (lead): a page that addresses or quotes the owner is trimmed in the copy instead of refused; labels,
  signature lines and Reproduce sections are left out; the cuts are listed beside the folder (`home/friends_trim.py`).
- Status: COMPLETE
