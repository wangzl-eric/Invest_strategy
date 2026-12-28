### 2026-12-28 — G312: QQQ and DIA signed off for the comparison lines (DX221) (researcher session research lead)
- The owner signed off the daily prices of QQQ and DIA from Yahoo (`yfinance/bars/benchmark_etf/1d`) as WARN, in the word
  "签收", for the comparison lines on charts and in tables only. The question had named the four wrong vendor dividends and
  their size (0.1 to 0.24 points in one year each). The rows are not patched; the known issue stays open.
- The lines M-254 (Nasdaq 100) and M-255 (Dow) go from `off` to `click`: their names stand in the legend of every shared
  growth chart, a click draws them.
- No strategy, test or gate reads these prices. No trial, no look.
- Docs updated: `docs/guides/benchmark_lines.md`, `docs/guides/local_file_ingest.md`,
  `docs/data/history/2026-12-28_benchmark_etf_verification.md`.
- Files: `knowledge/shared/benchmark_lines.yaml`, `tests/unit/test_benchmark_lines.py`, `docs/data/ledger.jsonl`,
  `docs/data/DATA_TRACKER.md`.
- Status: COMPLETE
