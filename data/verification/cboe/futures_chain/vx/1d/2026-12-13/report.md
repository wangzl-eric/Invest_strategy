# Verification: `cboe/futures_chain/vx/1d` (2026-12-13)

**Status: WARN** (PASS 16, WARN 5, FAIL 0, SKIP 0)

| Status | Level | Check | Detail |
|---|---|---|---|
| PASS | L0 | `manifest` | {"status": "success", "stamp": "20261212T171757Z"} |
| PASS | L0 | `raw_sha256` | {"files": 652, "changed_or_missing": []} |
| PASS | L0 | `rows_settlements` | {"clean": 46597, "manifest": 46597} |
| PASS | L1 | `unique_expiry_trade_date` | {"duplicates": 0} |
| WARN | L1 | `settle_present_when_traded` | {"traded_rows": 37032, "without_settle": 20, "share": 0.0005400734499891985, "by_expiry_year": {"2014": 20}, "rows_without_settle_not_traded": 114} |
| PASS | L1 | `archive_settles_agree` | {"settles_from_archive": 826, "rows_added_from_archive": 799, "archive_settle_conflicts": 0} |
| PASS | L1 | `settle_finite` | {"rows": 0} |
| PASS | L1 | `settle_positive` | {"rows": 0} |
| PASS | L2 | `expiry_wednesday_or_tuesday` | {"contracts": 638, "share": 1.0, "other": []} |
| PASS | L2 | `no_rows_after_expiry` | {"rows": 0} |
| WARN | L3 | `settle_inside_low_high` | {"rows": 2943, "rows_with_range": 37032} |
| WARN | L2 | `sessions_vs_cfe_calendar` | {"sessions": 3682, "first": "2012-04-23", "last": "2026-12-11", "missing": [], "off_calendar": ["2015-04-03", "2018-12-05", "2025-01-09"]} |
| PASS | L2 | `monthly_contract_gaps` | {"expired_monthly": 167, "with_gaps": {}} |
| PASS | L6 | `final_settle_present` | {"expired_monthly": 167, "share": 1.0} |
| PASS | L3 | `volume_and_open_interest` | {"negative_rows": 0, "sessions_with_front_open_interest": 0.9997284084736556} |
| PASS | L3 | `adds_up_to_exchange_totals` | {"sessions": 3509, "volume": {"share_within_1pct": 0.9960102593331434, "days_off": 14, "files_below_totals": 13, "first_days_off": ["2017-11-20", "2017-11-21", "2017-11-22", "2017-11-24", "2017-11-27"], "by_year": {"2017": 9, "2025": 5}}, "open_interest": {"share_within_1pct": 0.9974351667141635, "days_off": 9, "files_below_totals": 7, "first_days_off": ["2024-05-21", "2025-06-30", "2025-07-08", "2025-10-13", "2026-03-03"], "by_year": {"2024": 1, "2025": 3, "2026": 5}}} |
| PASS | L5 | `slope_sign_on_stress_dates` | {"agree": ["2015-08-24", "2018-02-05", "2020-03-16", "2024-08-05", "2025-04-04"], "disagree_or_missing": [], "share_of_all_sessions_agreeing": 0.9139961654341276, "sessions": 3651} |
| PASS | L6 | `convergence_to_vix` | {"median_gap_shrinks_at_every_step": true, "one_day_over_twenty": 0.12730525736306128} |
| WARN | L5 | `settles_vs_pysystemtrade` | {"sessions": 2850, "first": "2012-10-25", "last": "2024-03-27", "median_ticks": 1.0000000000000142, "p95_ticks": 12.60000000000002, "share_within_1_tick": 0.5101754385964913, "one_contract_VXH2020": {"sessions": 18, "median_ticks": 2.400000000000002, "p95_ticks": 11.549999999999965}} |
| WARN | L5 | `returns_vs_pysystemtrade` | {"daily": {"periods": 2713, "corr": 0.6105973665564698, "tracking_error_a_year": 0.44330086254352546}, "weekly": {"periods": 597, "corr": 0.9475453070310944, "tracking_error_a_year": 0.16201455089804243, "timing_only_reference": 0.9143113261460422}, "monthly": {"periods": 138, "corr": 0.9760713703822926, "tracking_error_a_year": 0.11774935857882983, "timing_only_reference": 0.980192567852854}} |
| PASS | L6 | `final_settle_vs_vix_open` | {"expiries": 623, "median_gap": 0.018297533810660335, "max_gap": 0.19420289855072462} |

SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).
