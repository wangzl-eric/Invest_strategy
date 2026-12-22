# FRED macro verification — 2026-12-22

**Status: PASS** — 6,554 observations, 6 series

- Dataset-level FAIL: `{}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `{"dates": 12618, "within_0.011": 0.9998414962751625, "max_abs": 0.02000000000000024}`
- L5 ZQ expiry settle vs DFF: `{"contracts": 107, "within_0.5bp": 1.0, "max_abs_bp": 0.36290322580612155}`
- L5 H.4.1 buckets = TREAST: `{"weeks": 1250, "within_tolerance": 1.0, "max_abs_mn": 2.0}`
- Golden: 5/5 pass (0 not run: the lake has no file; not run never counts as passed)
- Read from the lake (outside this manifest): DFF, DGS10, DGS2, T10Y2Y, TREAS10Y, TREAS15, TREAS1590, TREAS1T5, TREAS5T10, TREAS911Y, TREAST, UNRATE
- Checks not run (series not in the lake): —

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| BAA | Monthly | 1,295 | 1919-01-01 | 2026-11-01 | — | — |
| AAA | Monthly | 1,295 | 1919-01-01 | 2026-11-01 | — | — |
| GS10 | Monthly | 884 | 1953-04-01 | 2026-11-01 | — | — |
| FEDFUNDS | Monthly | 869 | 1954-07-01 | 2026-11-01 | — | — |
| DRTSCILM | Quarterly | 147 | 1990-04-01 | 2026-10-01 | — | — |
| USREC | Monthly | 2,064 | 1854-12-01 | 2026-11-01 | — | — |
