# FRED macro verification — 2026-12-22

**Status: FAIL** — 6,554 observations, 6 series

- Dataset-level FAIL: `{"L6_golden": [{"series": "UNRATE", "date": "2020-04-01", "want": 14.8, "got": null, "pass": false}, {"series": "DGS10", "date": "2020-03-09", "want": 0.54, "got": null, "pass": false}, {"series": "DGS10", "date": "2020-08-04", "want": 0.52, "got": null, "pass": false}]}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `null`
- L5 ZQ expiry settle vs DFF: `null`
- L5 H.4.1 buckets = TREAST: `null`
- Golden: 0/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| USREC | Monthly | 2,064 | 1854-12-01 | 2026-11-01 | — | — |
| BAA | Monthly | 1,295 | 1919-01-01 | 2026-11-01 | — | — |
| AAA | Monthly | 1,295 | 1919-01-01 | 2026-11-01 | — | — |
| GS10 | Monthly | 884 | 1953-04-01 | 2026-11-01 | — | — |
| FEDFUNDS | Monthly | 869 | 1954-07-01 | 2026-11-01 | — | — |
| DRTSCILM | Quarterly | 147 | 1990-04-01 | 2026-10-01 | value_domain | — |
