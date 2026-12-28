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
