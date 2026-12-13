# Verification: `ken_french/factors/us/native` (2026-12-13)

**Status: FAIL** (PASS 35, WARN 5, FAIL 1, SKIP 0)

| Status | Level | Check | Detail |
|---|---|---|---|
| PASS | L0 | `manifest` | {"status": "success", "stamp": "20261213T023430Z"} |
| PASS | L0 | `raw_sha256` | {"files": 6, "changed_or_missing": []} |
| PASS | L0 | `rows_mom_monthly` | {"clean": 1198, "manifest": 1198} |
| PASS | L0 | `rows_mom_annual` | {"clean": 99, "manifest": 99} |
| PASS | L0 | `rows_mom_daily` | {"clean": 26259, "manifest": 26259} |
| PASS | L0 | `rows_ff5_monthly` | {"clean": 4560, "manifest": 4560} |
| PASS | L0 | `rows_ff5_annual` | {"clean": 372, "manifest": 372} |
| PASS | L0 | `rows_ff5_daily` | {"clean": 95640, "manifest": 95640} |
| PASS | L0 | `rows_ff3_monthly` | {"clean": 4816, "manifest": 4816} |
| PASS | L0 | `rows_ff3_annual` | {"clean": 396, "manifest": 396} |
| PASS | L0 | `rows_ff3_daily` | {"clean": 105440, "manifest": 105440} |
| PASS | L1 | `unique_date_series` | {"mom_monthly": 0, "mom_annual": 0, "mom_daily": 0, "ff5_monthly": 0, "ff5_annual": 0, "ff5_daily": 0, "ff3_monthly": 0, "ff3_annual": 0, "ff3_daily": 0} |
| PASS | L1 | `values_finite` | {"mom_monthly": 0, "mom_annual": 0, "mom_daily": 0, "ff5_monthly": 0, "ff5_annual": 0, "ff5_daily": 0, "ff3_monthly": 0, "ff3_annual": 0, "ff3_daily": 0} |
| PASS | L2 | `start_ff3_monthly` | {"first": "1926-07-31", "stated": "1926-07-31"} |
| PASS | L2 | `start_ff3_daily` | {"first": "1926-07-01", "stated": "1926-07-01"} |
| PASS | L2 | `start_ff5_monthly` | {"first": "1963-07-31", "stated": "1963-07-31"} |
| PASS | L2 | `start_mom_monthly` | {"first": "1927-01-31", "stated": "1927-01-31"} |
| PASS | L2 | `coverage` | {"mom_monthly": ["1927-01-31", "2026-10-31", 1198], "mom_annual": ["1927-12-31", "2025-12-31", 99], "mom_daily": ["1926-11-03", "2026-10-30", 26259], "ff5_monthly": ["1963-07-31", "2026-10-31", 760], "ff5_annual": ["1964-12-31", "2025-12-31", 62], "ff5_daily": ["1963-07-01", "2026-10-30", 15940], "ff3_monthly": ["1926-07-31", "2026-10-31", 1204], "ff3_annual": ["1927-12-31", "2025-12-31", 99], "ff3_daily": ["1926-07-01", "2026-10-30", 26360]} |
| PASS | L2 | `monthly_no_missing_month` | {"mom_monthly": 0, "ff5_monthly": 0, "ff3_monthly": 0} |
| PASS | L2 | `daily_weekdays_after_1952` | {"mom_daily": 0, "ff5_daily": 0, "ff3_daily": 0} |
| WARN | L2 | `sessions_mom_daily` | {"from_1953": {"calendar_weekdays": 18582, "missing": 0, "off_calendar": 0, "dates": []}, "before_1953": {"calendar_weekdays": 6536, "missing": 1, "off_calendar": 0, "dates": ["missing 1927-06-13"], "saturdays_not_checked": 1142}} |
| PASS | L2 | `sessions_ff5_daily` | {"from_1953": {"calendar_weekdays": 15940, "missing": 0, "off_calendar": 0, "dates": []}, "before_1953": {"calendar_weekdays": 0, "missing": 0, "off_calendar": 0, "dates": [], "saturdays_not_checked": 0}} |
| WARN | L2 | `sessions_ff3_daily` | {"from_1953": {"calendar_weekdays": 18582, "missing": 0, "off_calendar": 0, "dates": []}, "before_1953": {"calendar_weekdays": 6621, "missing": 1, "off_calendar": 0, "dates": ["missing 1927-06-13"], "saturdays_not_checked": 1158}} |
| PASS | L3 | `scale_ff5_monthly` | {"median_abs_mkt_rf": 0.027999999999999997} |
| PASS | L3 | `scale_ff5_daily` | {"median_abs_mkt_rf": 0.004699999999999999} |
| PASS | L3 | `scale_ff3_monthly` | {"median_abs_mkt_rf": 0.0297} |
| PASS | L3 | `scale_ff3_daily` | {"median_abs_mkt_rf": 0.0046} |
| PASS | L3 | `missing_sentinels` | {} |
| PASS | L6 | `daily_compounds_to_monthly_ff3` | {"months": 1204, "share": 0.9966777408637874, "median_gap_pp": 0.0382003366867517, "worst": ["1931-09", "1989-05", "1930-01"]} |
| WARN | L6 | `daily_rf_compounds_to_monthly_ff3` | {"months": 1204, "share": 0.33222591362126247, "median_gap_pp": 0.03907476682877006, "worst": ["1931-03", "1951-01", "1929-08"], "rebuilt_rate_prints_the_same": 0.9908573596358118, "printed_error_pp_a_year": 0.26159505396963945, "printed_error_worst_year": [1949, -1.11]} |
| PASS | L6 | `daily_compounds_to_monthly_ff5` | {"months": 760, "share": 0.9973684210526316, "median_gap_pp": 0.0423383180996207, "worst": ["1989-05", "1973-12", "1980-01"]} |
| WARN | L6 | `daily_rf_compounds_to_monthly_ff5` | {"months": 760, "share": 0.32105263157894737, "median_gap_pp": 0.040841064958232816, "worst": ["1965-12", "1967-05", "2026-07"], "rebuilt_rate_prints_the_same": 0.9873902132998745, "printed_error_pp_a_year": 0.22777019291420264, "printed_error_worst_year": [2003, -1.02]} |
| PASS | L6 | `ff3_equals_ff5_daily` | {"dates": 15940, "share_Mkt-RF": 1.0, "largest_gap_pp_Mkt-RF": 0.0, "share_RF": 1.0, "largest_gap_pp_RF": 0.0, "share": 1.0} |
| FAIL | L6 | `ff3_equals_ff5_monthly` | {"dates": 760, "share_Mkt-RF": 0.7789473684210526, "largest_gap_pp_Mkt-RF": 0.07000000000000062, "share_RF": 1.0, "largest_gap_pp_RF": 0.0, "share": 0.7789473684210526} |
| PASS | L6 | `monthly_compounds_to_annual_ff3` | {"years": 99, "rf_share": 1.0, "mkt_share_compounded_excess": 0.30303030303030304, "mkt_share_market_minus_bill": 1.0} |
| PASS | L5 | `worst_market_day` | {"worst": "1987-10-19", "known": "1987-10-19"} |
| PASS | L5 | `spy_vs_market_monthly` | {"months": 405, "first": "1993-02", "corr": 0.9873062785874742, "mean_gap_pp_a_year": 0.18537008444737496} |
| WARN | L5 | `spy_vs_market_daily` | {"days": 8496, "corr": 0.9786003985283483} |
| PASS | L5 | `rf_vs_fred_bill` | {"months": 873, "first": "1954-02", "last": "2026-10", "corr": 0.9926529700452897, "median_abs_gap_pp_a_year": 0.19472959995215453, "corr_of_changes_by_shift": {"-1": 0.024606113638936167, "0": 0.6804890909325922, "1": 0.09966280056757161}, "best_shift": 0} |
| PASS | L5 | `rf_timing_vs_fred_bill` | {"best_shift_months": 0} |
| PASS | L5 | `market_vs_sp500_futures` | {"months": 332, "first": "1982-10", "last": "2010-05", "corr": 0.9820755144615471, "corr_to_1992": 0.9814448586441848} |

SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).
