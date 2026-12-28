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
