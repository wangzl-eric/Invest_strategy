### 2026-12-27 — RF-TEAM: G293: the basket page shows how a basket came through the bad stretches (危机时期) (researcher session strategy-basket)
- What changed and why: the owner asked to see, for a basket, how it got through share-market falls and the months when
  shares, Treasuries and the dollar fell together, what it held then, and the days with VIX above 25 and about half a month
  on either side, beside the S&P 500 at the same 10% volatility (lead's brief, 2026-12-27; DX203). A second closed fold
  under the basket, 危机时期: the falls of SPY of 10% or more from the 252-session high (a rule, no typed dates), the
  months with all three down, the fearful days, and NBER's recessions, with what each strategy held. A display: nothing
  passes or fails by it, nothing is chosen, no strategy was run again, no ledger row, no gate, no new curve. Worked out
  only when the fold is opened (`?part=crisis`), so ticking costs what it did.
- Built on G309's modules (lead, 2026-12-27): the stretches from `alpha_research/portfolio/bad_times.py`, the holdings
  from `portfolio/held.py` (said only where they give back the saved daily series to 1e-9); none of its own.
  `alpha_research/portfolio/basket_periods.py` keeps the three small calculations the page needs (holdings by class, a
  year's pace and volatility, whether a fall is still open); the parts of a stretch that add up to its return
  (`money_weighted`) moved into `basket.py`, used by the deepest falls too.
- The share of days near a VIX above 25 is said in whole tenths only (约三成), with no day counts inside or outside:
  beside the number of days a finer figure gives away a VIX date (lead's rule, 2026-12-27).
- How it was checked: a test with the answer worked out by hand on made-up days for every kind of number (DX204); page
  tests on made-up funds and FRED series; the home page and G309 test files on Python 3.12 and 3.10; the page looked at
  on the real saved series at 1440 and 375.
- Files: `alpha_research/portfolio/basket_periods.py` (new), `alpha_research/portfolio/basket.py`,
  `alpha_research/research_pack/home/basket.py`, `tests/unit/test_basket_periods.py` (new), `tests/unit/test_basket_page.py`,
  `docs/guides/research_home_page.md`
- Status: COMPLETE (pull request open, not merged).

### 2026-12-27 — RF-TEAM: G293: three faults an independent read found in 危机时期 (researcher session strategy-basket)
- A screen of futures marked only its long-short book as one. Its long-only books read as books of funds, so the S&P
  beside them was taken from open to open and their holdings were split into fund classes. Every saved book of a futures
  screen or review now carries the mark (`Item.futures`), which the page reads instead of the words.
- In the storm table a fund without a price was named with its number of days, an exact count of days near a high VIX. It
  is now named with no number there; in the other tables the count stays.
- The test of one opened fall gave the same figures as a plain sum of the days. Its days are now large enough that it
  does not.
- Known and left: a condition test of a futures book is not marked (no such run is saved).
- Files: `alpha_research/research_pack/home/basket.py`, `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE (pull request open, not merged).

### 2026-12-27 — RF-TEAM: G293: the basket page read against screen rule set 4 (researcher session strategy-basket)
- The research lead asked for the page and its guide to be checked against the five rules of PR #499.
- The page said of every book on a no-trade band that a fund with a target of zero is still held a little. From rule set 4
  on a zero is sold in full, so the note is now said of set-3 books only.
- A set-4 screen whose saved files are incomplete would have been told that only 70% of the bill rate came off it. Its
  record says it took the whole rate (`cash_accrual: sessions_252`), and the page now reads that before anything else.
- The paragraph on cash, the note on missing files and the guide name the older rules where they speak of 70%.
- No recorded number moves: no screen of rule set 4 is saved yet.
- Left for later: the group 没通过，但能帮池子分散 does not set a book with a switch beside the same method without it.
  `portfolio/held.py` (G309) builds a screen's holdings without the full exit of set 4, so from the code a set-4 screen's
  holdings would be shown as 对不上.
- Files: `alpha_research/research_pack/home/basket.py`, `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE (pull request open, not merged).

### 2026-12-28 — RF-TEAM: G293: a second beta, and the gated books of the group beside their method without the gate (researcher session strategy-basket)
- The owner asked for two betas in the number table: against the S&P 500 as it is, and against the S&P 500 held at the same
  10% volatility (the first over the S&P's own first, so the S&P's is 1). The money the S&P holds at that volatility, the
  reason its first number is not 1, now stands beside the number instead of only in the notes under the table.
- A gated book in 没通过，但能帮池子分散 now shows the three ticks of the same method without its gate, from the same run and its
  own replay. No ranking changes.
- The page's remembered answers are now keyed on the books without a gate too; a test found that a change in one of them
  alone would have left an old line on the page.
- Not covered: a switch screen of screen rule set 4 saves only its baseline book without the gate, and none is saved yet.
- Added at the research lead's request: the owner had met two Sharpe ratios for the old base book under one name. Under the
  three scales one sentence now says that the pool of one strategy is sized again every month here, and gives the figure of
  the same series held at one size over the same months, computed when the page is served. No method changes.
- Files: `alpha_research/research_pack/home/basket.py`, `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE (pull request open, not merged).
- After main (PR 503) was merged in, the second beta read 0.32 here and 0.31 in the shared chart's table below for the pool:
  one divided the two first betas, the other regresses on the S&P held at 10%. The page now takes the chart's arithmetic;
  what 10% means does not change.
