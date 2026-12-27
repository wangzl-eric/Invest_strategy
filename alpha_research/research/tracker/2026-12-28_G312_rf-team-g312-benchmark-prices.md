### 2026-12-28 — G312: QQQ and DIA prices for the comparison lines (researcher session research lead)
- The owner approved the fetch of the daily prices of QQQ and DIA from Yahoo (free) for two comparison lines on charts
  (DX217). New universe `benchmark_etf`, a dataset of its own (`yfinance/bars/benchmark_etf/1d`): `etf_us`, `vix_etp`
  and every strategy universe are unchanged. Display data only.
- New verifier with tests. First run: PASS 16, WARN 1, FAIL 1, SKIP 1. FAIL: DIA's 2000 return is 1.19 points under
  the prospectus NAV figure (limit 1.00, fixed before the values were read, not moved); the year-end close stands 1.0%
  under the index level. The data set is not signed off.
- Review the same day: four vendor dividend rows are wrong and had passed (QQQ 2010-06-25 doubled, 2011-12-27 extra,
  2020-09-21 missing, DIA October 2014 missing). Added `dividends_per_fiscal_year` (against the SEC filings) and
  `dividend_schedule`. Now PASS 16, WARN 3, FAIL 3, SKIP 1. Data not patched; known issue `benchmark-dividends`;
  correct or annotate is the lead's and the owner's decision.
- Files: `alpha_research/quant_data/verify_benchmark_etf.py`, `tests/unit/test_verify_benchmark_etf.py`,
  `alpha_research/quant_data/pipelines/ingest_etf_bars.py`, `docs/data/history/2026-12-28_benchmark_etf_verification.md`,
  `data/verification/yfinance/bars/benchmark_etf/`, `docs/guides/data_verification_sop.md`,
  `docs/guides/local_file_ingest.md`, `docs/data/ledger.jsonl`, `docs/data/DATA_TRACKER.md`
- Status: COMPLETE (the sign-off is the owner's)
