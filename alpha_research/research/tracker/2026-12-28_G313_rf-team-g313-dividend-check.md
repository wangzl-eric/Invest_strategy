### 2026-12-28 — G313: ETF dividend list: gaps recorded as a known issue, and a check that rings (researcher session research lead)
- What changed or was discussed, and why: Yahoo's dividend list for the strategies' ETFs has gaps and doubled rows.
  The owner was told the data stays as it is, the gaps are a known issue and a check rings when it happens again. A rule
  on each fund's own payment calendar named 97 places in its first version (87 missing, 10 paid twice): 27 proven
  vendor errors, 4 the fund's own doing, 66 open (the counts after the repair are in the entry below). `verify_etf` FAILs on a place that is not listed, and the ingest prints it. No
  trial, no ledger row of a test, no verdict, no lake change. A second agent's own program finds the same places (its
  first run had joined two pairs of lost payments into one row each and left out the five of the last year), and
  ten errors put in on purpose were answered as written down beforehand; it also found that the first version was
  silent about the last year of 114 of 120 funds (repaired). What the rule cannot see is in the history note.
- Files: `alpha_research/quant_data/{dividend_calendar.py,verify_etf.py,pipelines/ingest_etf_bars.py}`,
  `docs/data/known/etf_us_dividend_gaps.csv`, `docs/data/history/2026-12-28_etf_dividend_gaps.md`,
  `docs/data/{ledger.jsonl,DATA_TRACKER.md}` (issue `dividend-gaps`), `docs/guides/data_verification_sop.md`,
  `tests/unit/test_dividend_calendar.py`
- Status: COMPLETE

### 2026-12-28 — G313: the dividend check repaired after a third person tried to break it (research lead's session)
- What changed or was discussed, and why: four places the rule does not name today are listed (BOTZ 2024-12-28, XBI
  2026-03-24, CIBR 2021-03-26, TIP 2014-10-01); a fund that stopped paying is a kind of its own (INDA, SKYY); a fund
  too short to judge rings unless listed as `short` (15 listed), so a vanished list is seen; a double repaired beside
  a third payment is now gone; a damaged list file is refused with its line; the report's line splits known rows into
  found today and only carried on. The words now say when a lost payment rings. The list holds 103 places (91 missing,
  10 paid twice, 2 stopped; 27 proven, 4 the fund's own, 72 open); the rule finds 99 of them on the lake of
  2026-12-28. No trial, no verdict, no lake change.
- Files: `alpha_research/quant_data/{dividend_calendar.py,verify_etf.py,pipelines/ingest_etf_bars.py}`,
  `docs/data/known/etf_us_dividend_gaps.csv`, `docs/data/history/2026-12-28_etf_dividend_gaps.md`,
  `docs/data/{ledger.jsonl,DATA_TRACKER.md}`, `docs/guides/data_verification_sop.md`,
  `tests/unit/{test_dividend_calendar.py,test_verify_etf.py}`
- Status: COMPLETE
