### 2026-12-28 — G309: the close-up page /closeup: one strategy on the bad days (researcher session strategy-basket)
- What changed: a new page of the home page, `/closeup`. For each strategy of a short list it shows what it held and
  earned in recessions, when VIX was high, when shares fell and in the months when shares, Treasuries and the dollar all
  fell, beside its simple portfolio. Saved series and holdings only: no strategy run again, no trial, no ledger row. The
  four rules and the holdings' proof are the ones already on main; `months_all_down` now takes a change smaller than
  1e-9 of the level as no fall (rounding), which moves no number of the basket page.
- Files: `alpha_research/research_pack/home/closeup.py`, `closeup.yaml`, `server.py`, `basket.py` (a link),
  `alpha_research/portfolio/bad_times.py`, `tests/unit/test_closeup.py`, `tests/unit/test_bad_times.py`,
  `docs/guides/research_home_page.md`.
- Status: COMPLETE

### 2026-12-28 — G309: repairs to /closeup after the second reading (researcher session strategy-basket)
- What changed: the lead's two checkers found the numbers right and asked for wording and behaviour repairs before the
  page goes live. The S&P column is headed as the 10%-volatility series it is; 说明什么 decides on the book's own total
  after costs and calls a class the main one only when it is most of it; "better / about the same / worse" is one rule
  (3 points, on the totals as printed) in every place; the list, an unknown address and the kept page behave when the
  list is bad, the address is not listed or a record or lake file moves; plainer words, the in-sample sentence on top,
  classes instead of single funds for a book of many funds, empty columns left out. No number of a strategy changes.
- Files: `alpha_research/research_pack/home/closeup.py`, `closeup.yaml`, `basket.py` (the link is drawn safely),
  `tests/unit/test_closeup.py`, `docs/guides/research_home_page.md`.
- Status: COMPLETE
