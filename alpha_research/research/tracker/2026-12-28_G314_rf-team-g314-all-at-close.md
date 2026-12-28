### 2026-12-28 — G314: every strategy's day is marked at the close (DX218): pages, home check, one sentence (researcher session Sonnet for the research lead)
- Owner decision DX218: a day ends at the close for every book, and one plain volatility (sd of the daily returns above
  cash x sqrt(252)). Accounting only. No trade moves, no screen, review, look or variant was run, no record was changed,
  and nothing after a run's last recorded day was read. No trial.
- Core: `alpha_research/portfolio/at_close.py` marks a screen's saved book at each close (same trades at the same opens,
  same costs; the growth over the run is proven against the saved series), with `held.py` and `corrected.py` (the two
  corrected books' holdings). Every live page reads a screen's series from `at_close.mark_file`.
- Pages: the two-clock code is gone from the basket page, `/returns`, the covers, the strengths and the block of hard
  times (what the second handbook's builder still imports stays until it is rebuilt). The S&P 500 and 60/40 are read
  close to close. One sentence in each page's details says how days are marked and that the recorded numbers were booked
  from open to open: on the same days one book's Sharpe ratio (interest on cash taken off) moves by at most 0.023, and
  none changes sign; `tests/unit/test_at_close.py` holds the sentence to the real shelf.
- The kept list of baskets showed the numbers saved with each row, so ones measured the old way. It now shows today's
  numbers for every row and says once that the saved ones were measured another way. No row is rewritten.
- `research_pack home check` counts the screen books marked at the close and the cards with a book that cannot be
  marked (36 and 0 today), and exits 1 when a book stands beside others that is not the marked series. It takes about
  20 seconds where the ledger and saved runs are, and is skipped with a line without them.
- Seen at 1440 and 375 wide: the basket page with two of the owner's kept baskets, `/returns`, the cards tab. No
  sideways scroll and no script error. Every screen cover's series equals the basket shelf's and `/returns`' day for
  day. The Sharpe ratio column of `/returns` is over the days shared with the old base book, as before.
- Not done here: the second handbook (`strategies/saved_basket_v1`) still passes the hours it froze; an independent
  recount of the 36 books.
- Docs updated: `docs/guides/research_home_page.md`, `alpha_research/portfolio/README.md`. `friends_edits.yaml` and
  `CLAUDE.md` were searched or left (no sentence about two clocks there; `CLAUDE.md` is not edited by this work).
- Files: `alpha_research/portfolio/`, `alpha_research/research_pack/home/`, `docs/guides/research_home_page.md`,
  `.gitignore`, `tests/`.
- Status: IN PROGRESS (handbook and independent check open)

### 2026-12-28 — G314: the second handbook rebuilt with the one ruler (DX218) (researcher session for the research lead)
- Accounting on saved results only: no screen, review, look or variant, no record changed, no trial. The owner's list of
  baskets was not written.
- Sharpe ratio (interest on cash taken off), old to new: the saved basket 0.88 to 0.86, buy-only 0.81 to 0.78, 60/40
  0.86 to 0.86. Deepest fall: -20.6% to -21.8%, -23.0% to -22.5%, -22.3% unchanged. The window ends 2025-03-24.
- The conclusion stays "level with 60/40" for the saved basket (the gap is far inside one normal error) and "a little
  lower" for buy-only. After the loan's interest both are below 60/40. Half and half with 60/40, buy-only, after the
  loan is now a little below 60/40 (it was level).
- The sentences on two hours, the basket page's other sizes and the request to fix that page are gone. The lead's box is
  out of the page. The second reader's old record is kept as `second_reader_before_DX218.yaml`; nobody has recounted or
  read the new page, so guard E-10 is red.
- The two-clock leftovers are removed: `vol_times` and `vol_how` in `knowledge/shared/book_chart.py`, `Clocks` in
  `alpha_research/portfolio/basket.py` and its one use in the home basket, with their tests.
- Docs updated: the handbook's `README.md`, `docs/plans/2026-12-28_basket_handbook_plan.md` (sections 10 and 12).
- Files: `alpha_research/research/strategies/saved_basket_v1/handbook/`, `knowledge/shared/book_chart.py`,
  `alpha_research/portfolio/basket.py`, `alpha_research/research_pack/home/basket.py`, `tests/unit/`.
- Status: IN PROGRESS (a second person's recount and reading of the handbook, and of the 36 books)

### 2026-12-28 — G314: a second person's check (Opus session for the research lead)
- Accounting only, nothing recorded, no trial. Every book on the shelf, the 73 different kept baskets, the shared-days
  Sharpe ratios of `/returns` and the second handbook agree with a program written apart from the branch.
- The second handbook is read and signed (`second_reader.yaml`); its page is rebuilt with that one line changed.
- Open: the marking accepts bars that are not the run's own (opens and closes swapped, or a session off), and no test
  notices the first of the two for bars taken from the lake; on today's main the page `/closeup` still calls the
  open-to-open reader this branch removes.
- Files: `strategies/saved_basket_v1/handbook/`, `docs/plans/2026-12-28_basket_handbook_plan.md`, this entry.
- Status: IN PROGRESS (the two open points)

### 2026-12-28 — G314: the two open points repaired (researcher session for the research lead)
- Accounting only, nothing recorded, no trial. Every series of the shelf and every cover is the same as before the
  repair, bit for bit; all saved screens of ETFs pass the new check.
- The bars a book is marked with are held against the open-to-open return each run saved, fund by fund
  (`at_close.check_bars`, on `open x tr_index / close`; on raw opens a dividend or a split would look like a fault).
  Real bars give it back exactly; every planted fault is refused (swapped, a session off, another fund's, one wrong
  open or close, dividends left out). A run without that record is refused by name. No day is excused so far.
  Not seen by this check: the record holds opens, so a close that the data source itself has wrong, with its
  total-return index built from it, passes (it moves return between two neighbouring days, not their total). A fault
  that changes open and close by the same factor passes too and leaves the marking unchanged.
- `held.held` and `mark_file` raise when a book a study booked again is read without the study's days; the card covers
  now hand them in for both books of such a run.
- `/closeup` (from main) reads the S&P 500 and 60/40 close to close; its equal-share line puts each fund's night and day
  together before averaging (before this it had about half its return and volatility on the marked holdings); it says
  the DX218 sentence once.
- Docs updated: `docs/guides/research_home_page.md`, `alpha_research/portfolio/README.md`.
- Files: `alpha_research/portfolio/`, `alpha_research/research_pack/home/`, `tests/unit/`.
- Status: COMPLETE (this session's part; merge is the lead's)

### 2026-12-28 — G314: two gaps of the price check closed (researcher session, lead's last plan)
- Accounting only, nothing recorded, no trial, no number on a page moved: the 46 books of the shelf are the same bit for
  bit as before this change, the kept baskets and the 26 covers too, and no real book is refused.
- Why: the check compared only the return from one open to the next. A close, or opens all off by one factor, never
  showed in it, and a day with no return from the bars was left out of the comparison (a hole in `tr_index` alone hid
  a wrong close).
- Now (`at_close.check_bars`), for every fund of a run, held or not: the open and the close lie within that day's low
  and high (1e-6 for rounding; bars without low and high are refused), and a day with a saved return and no return
  from the bars refuses the book. Real ETF bars have neither on any day (1,070,199 fund-days with a saved return, run
  bars and lake bars), so no page leaves a fund out.
- Planted on copies of the 36 screen books, still accepted with another number: one close 1% wrong inside the day's
  range with its total-return index built from it (11 of 72 plants); one open 0.09% wrong, under the line of 0.1%
  (33 of 72); one day filled with the previous day's bar (13, the largest day 0.22%); for a fund that pays nothing,
  every close set to its open (12, the largest day 6%). The first and last are the stated limit: a close wrong at the
  source and inside the day's range.
- The test fixtures' bars now carry low and high. Docs updated: `docs/guides/research_home_page.md`,
  `alpha_research/portfolio/README.md`, the docstrings of `at_close.py`. The handbook page has the lead's box and is
  signed again; no number on it changed.
- Files: `alpha_research/portfolio/`, `tests/unit/`, `strategies/saved_basket_v1/handbook/`.
- Status: COMPLETE (push and merge are the lead's)
