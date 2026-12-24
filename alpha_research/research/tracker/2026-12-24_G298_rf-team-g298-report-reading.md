### 2026-12-24 — G298: 研报探索: a column for research reports on the home page (researcher session 研究主管)
- Owner by voice, 2026-12-24: a column beside 发现库 that keeps two things from research reports, ways of working and
  ideas. The page `/reading` reads notes kept only on the owner's computer (git-ignored, under
  `data/research_feed/private/`); the repository, the static copy and the friends' edition hold none of their words and no
  link to the page. `/reading/file/<path>` serves only a PDF inside that folder that a note names. A note that is not in
  the agreed form is left out and named in one line; `home reading --check` lists such notes. No trial, no look at
  returns, no ledger entry.
- Files: `alpha_research/research_pack/home/{reading,server,cli,page}.py`, `tests/unit/test_home_reading.py`,
  `docs/guides/research_home_page.md`
- Status: COMPLETE (the page and its checks; the notes are written apart and stay on the computer)
