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
