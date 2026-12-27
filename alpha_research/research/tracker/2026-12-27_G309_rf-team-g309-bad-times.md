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
- The old base book (M-010), against the lead's three earlier files, recomputed with the lead's own method: all agree.
  The tables here differ on purpose in two ways. They size a book with one number for its whole record, not month by
  month. They date the dollar by release date, which changes the months that count as all three falling.
- Reviews take their holdings from the whole-share replay (saved shares and fills), not from the target weights.
- After a second reading and a reader's pass, repaired:
  - A screen's holding "the day before" a stretch was one session old. A screen's row is what is held over that day.
  - A screen runs open to open and was set beside the S&P 500 close to close. It is now on the same clock (futures
    screens are settle to settle and stay close to close). The old base book has no open-to-open series.
  - Days a futures book has on a shut market are counted. A storm a book covers in part is in neither the inside nor
    the outside row. A missing stake or cost is an error, not a zero.
  - A screen can hold a fund before the fund trades; the booking gives it 0 and the proof still passes. Three saved
    screen books do. Such holdings are now named. The booking itself is shared code: not changed, pinned by a strict
    xfail test (`tests/unit/test_screen_unpriced_stake.py`), for the lead to decide.
  - Tests added for rules that no test held.
- Not done: the page and its address (part 2).
- Files: `alpha_research/portfolio/bad_times.py`, `alpha_research/portfolio/held.py`,
  `alpha_research/portfolio/README.md`, `tests/unit/test_bad_times.py`, `tests/unit/test_held.py`,
  `tests/unit/test_screen_unpriced_stake.py`
- Status: IN PROGRESS
