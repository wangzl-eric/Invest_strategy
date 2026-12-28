### 2026-12-28 — G313: ETF dividend list: gaps recorded as a known issue, and a check that rings (researcher session research lead)
- What changed or was discussed, and why: Yahoo's dividend list for the strategies' ETFs has gaps and doubled rows.
  The owner was told the data stays as it is, the gaps are a known issue and a check rings when it happens again. A rule
  on each fund's own payment calendar names 97 places today (87 missing, 10 paid twice): 27 proven vendor errors,
  4 the fund's own doing, 66 open. `verify_etf` FAILs on a place that is not listed, and the ingest prints it. No
  trial, no ledger row of a test, no verdict, no lake change. A second agent's own program finds the same places, and
  ten errors put in on purpose are answered as written down beforehand; it also found that the first version was
  silent about the last year of 114 of 120 funds (repaired). What the rule cannot see is in the history note.
- Files: `alpha_research/quant_data/{dividend_calendar.py,verify_etf.py,pipelines/ingest_etf_bars.py}`,
  `docs/data/known/etf_us_dividend_gaps.csv`, `docs/data/history/2026-12-28_etf_dividend_gaps.md`,
  `docs/data/{ledger.jsonl,DATA_TRACKER.md}` (issue `dividend-gaps`), `docs/guides/data_verification_sop.md`,
  `tests/unit/test_dividend_calendar.py`
- Status: COMPLETE
