# FRED macro verification — 2026-12-21

**Status: FAIL** — 8,898 observations, 12 series

- Dataset-level FAIL: `{"L6_golden": [{"series": "DGS10", "date": "2020-03-09", "want": 0.54, "got": null, "pass": false}, {"series": "DGS10", "date": "2020-08-04", "want": 0.52, "got": null, "pass": false}]}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `null`
- L5 ZQ expiry settle vs DFF: `null`
- L5 H.4.1 buckets = TREAST: `null`
- Golden: 1/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| CPIAUCSL | Monthly | 958 | 1947-01-01 | 2026-11-01 | — | gaps |
| CPILFESL | Monthly | 838 | 1957-01-01 | 2026-11-01 | — | gaps |
| PCEPI | Monthly | 814 | 1959-01-01 | 2026-10-01 | — | — |
| PCEPILFE | Monthly | 814 | 1959-01-01 | 2026-10-01 | — | — |
| INDPRO | Monthly | 1,295 | 1919-01-01 | 2026-11-01 | — | — |
| RSAFS | Monthly | 419 | 1992-01-01 | 2026-11-01 | — | — |
| HOUST | Monthly | 815 | 1959-01-01 | 2026-11-01 | — | — |
| PAYEMS | Monthly | 1,055 | 1939-01-01 | 2026-11-01 | — | — |
| UNRATE | Monthly | 946 | 1948-01-01 | 2026-11-01 | — | gaps |
| GDP | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| GDPC1 | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| NCBEILQ027S | Quarterly, End of Period | 306 | 1945-10-01 | 2026-07-01 | — | gaps |
