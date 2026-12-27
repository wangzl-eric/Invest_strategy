### 2026-12-27 — G309: Holdings and results in bad times (researcher session rf-team)
- What: the calculations for a close-up of each tier-1 strategy (owner, by voice, 2026-12-27): what a book held and what
  it did in recessions, volatility storms, stock market falls and months in which shares, Treasuries and the dollar fell
  together. The rules for the stretches were fixed before any strategy was looked at.
- `bad_times.py`: the four rules and the total over a stretch. A stretch a book does not cover in full is missing,
  never cut. `held.py`: the holdings of a saved book, handed out only when they give the saved daily series back to
  1e-9, and the split of a stretch by holding, which adds up to the total.
- Accounting on saved stages only: no recorded spec run again, no look, no trial, no ledger row, no other setting.
- On this Mac (scratch, not in the repo) every saved book of the basket page went through every stretch. 41 of 46 books
  have proved holdings. Not proved: M-020, both IDEA-051 books (the page shows a corrected curve with no saved
  holdings), IDEA-095, IDEA-096. In every stretch of a proved book the parts add up to the total.
- The old base book (M-010) reproduces the lead's earlier figures when the dollar is dated by its reference date. The
  rule here dates it by release date, which changes which months count as all three falling.
- Reviews take their holdings from the whole-share replay (saved shares and fills), not from the target weights.
- Not done: the page and its address (part 2).
- Files: `alpha_research/portfolio/bad_times.py`, `alpha_research/portfolio/held.py`,
  `alpha_research/portfolio/README.md`, `tests/unit/test_bad_times.py`, `tests/unit/test_held.py`
- Status: IN PROGRESS
