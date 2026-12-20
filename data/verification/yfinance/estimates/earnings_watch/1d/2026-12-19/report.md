# Verification: `yfinance/estimates/earnings_watch/1d` (2026-12-19)

**Status: WARN** (PASS 13, WARN 3, FAIL 0, SKIP 1)

| Status | Level | Check | Detail |
|---|---|---|---|
| PASS | L0 | `raw_sha256` | {"files": 1, "changed_or_missing": []} |
| PASS | L0 | `rows_from_raw` | {"rows": 3744} |
| PASS | L1 | `schema` | {"columns": 9} |
| PASS | L1 | `unique_keys` | {"duplicates": 0} |
| PASS | L1 | `as_of` | {"rows_other_day": 0, "rows_fetched_other_day": 0} |
| PASS | L2 | `companies` | {"have": 26, "expected": 26, "missing": []} |
| PASS | L2 | `rows_per_company` | {"each": 144, "odd": {}} |
| PASS | L2 | `empty_values` | {"share": 0.0166, "by_company": {"AVGO": 17, "DELL": 30, "DLR": 15}} |
| WARN | L2 | `headline_usable` | {"not_usable": ["AVGO 0y eps_norm", "DELL +1q eps_norm", "DELL +1y eps_norm", "DLR +1q eps_norm"]} |
| PASS | L3 | `counts` | {"bad": 0} |
| PASS | L3 | `ranges` | {"revenue_not_positive": [], "eps_too_large": []} |
| PASS | L3 | `currency` | {"without": [], "not_usd": ["ASML", "TSM"]} |
| WARN | L3 | `low_avg_high` | {"outside": ["AVGO 0y eps_norm"]} |
| WARN | L3 | `avg_is_trend` | {"differ": ["AVGO 0q eps_gaap", "AVGO 0q eps_norm"]} |
| PASS | L4 | `period_ends` | {"odd": []} |
| PASS | L4 | `current_quarter` | {"ended_not_rolled": ["AVGO"], "over_60_days": {}} |
| SKIP | L5 | `against_previous` | "first stored day" |

SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).
