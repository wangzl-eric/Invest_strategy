# Verification: `cboe/bars/vol_indices/1d` (2026-12-13)

**Status: WARN** (PASS 10, WARN 3, FAIL 0, SKIP 0)

| Status | Level | Check | Detail |
|---|---|---|---|
| PASS | L0 | `manifest` | {"status": "success", "stamp": "20261212T171756Z"} |
| PASS | L0 | `raw_sha256` | {"files": 4, "changed_or_missing": []} |
| PASS | L0 | `rows_daily` | {"clean": 27800, "manifest": 27800} |
| PASS | L1 | `unique_symbol_date` | {"duplicates": 0} |
| PASS | L1 | `close_positive` | {"rows": 0} |
| WARN | L2 | `weekdays_and_gaps` | {"weekend_rows": 0, "gaps_over_7_days": {"SKEW": 1, "VIX": 0, "VIX9D": 0, "VVIX": 6}} |
| PASS | L2 | `vix_starts_1990` | {"first": "1990-01-02"} |
| WARN | L3 | `plausible_ranges` | {"VIX": 0, "VIX9D": 0, "VVIX": 6, "SKEW": 0} |
| WARN | L3 | `ohlc_order` | {"rows": 47, "rows_with_ohlc": 13345} |
| PASS | L5 | `vix_vs_fred_vixcls` | {"days": 9325, "first": "1990-01-02", "share": 1.0, "worst_dates": []} |
| PASS | L6 | `vix_record_close_2020_03_16` | {"matches_the_public_record": true} |
| PASS | L3 | `vix9d_moves_with_vix` | {"corr_daily_changes": 0.9556998597580864, "days": 3974} |
| PASS | L3 | `vvix_moves_with_vix` | {"corr_daily_changes": 0.7253605956575584, "days": 5121} |

SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).
