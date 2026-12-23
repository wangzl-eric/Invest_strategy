### 2026-12-23 — G283: friends' edition of the research home page (researcher session friends-builder)
- What: `research_pack home export <folder>` writes a static friends' edition of the home page (strategy cards, their
  committed exploration and backtest pages, findings, principles). Nothing of the owner or the team, nothing computed
  from paid exchange data, no page that draws the volatility index day by day, and a check over every written file
  (exit 1). The command uploads nothing; showing and hosting the folder wait for the owner. No trial, no backtest.
- Files: `alpha_research/research_pack/home/friends.py` (new), small hooks in `home/page.py` (`Links.no_page`) and
  `home/cli.py` (`export`), `tests/unit/test_home_friends.py`, `docs/guides/research_home_page.md`.
- Later the same day (lead): a page that addresses or quotes the owner is trimmed in the copy instead of refused; labels,
  signature lines and Reproduce sections are left out; the cuts are listed beside the folder (`home/friends_trim.py`).
- Again the same day, after PR #466 was merged into the branch (lead): the words for the team and for sign-offs, the
  working labels, the exchange-data remarks of the Treasuries page and the volatility panel of one chart are left out of
  the copy (rules in `friends_trim.py`, single sentences in the new `home/friends_edits.yaml`; a sentence no longer found
  fails the export); the check refuses each of these families; `404.html` added. No trial, no backtest.
- Second round the same day (lead), after the eight new exploration pages were merged in: shared market pages go in
  once; the lead's box is dropped from every page; broker, live capital and our own book are said in neutral words; the
  two pages that read the EIA energy futures are held out. No trial, no backtest.
- The upload script the same evening (lead): `research_pack home publish` exports, checks, asks the login page from outside,
  tries the door with an empty page, uploads and asks again (`home/friends_publish.py`, tests in
  `tests/unit/test_home_friends_publish.py`). Nothing is uploaded before the owner's yes (`--release`). No trial, no backtest.
- First upload: 2026-12-23 22:18, after the owner's click 做完就上传 at about 21:50. 128 files (70 cards, 53 report pages) made from
  origin/main 05836eed. Asked from outside without a login, the main address, the trial address and both uploads' own addresses
  answer eleven paths each with the login page only. What the site looks like after the login was not seen by the lead: only the
  account's owner can enter.
- Status: COMPLETE
