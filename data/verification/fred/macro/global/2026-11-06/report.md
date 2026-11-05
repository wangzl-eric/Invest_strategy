# FRED macro verification — 2026-11-06

**Status: WARN** — 195,154 observations, 41 series

- Dataset-level FAIL: `{}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `{"dates": 12603, "within_0.011": 0.9998413076251687, "max_abs": 0.02000000000000024}`
- L5 ZQ expiry settle vs DFF: `{"contracts": 107, "within_0.5bp": 1.0, "max_abs_bp": 0.36290322580612155}`
- L5 H.4.1 buckets = TREAST: `{"weeks": 1246, "within_tolerance": 1.0, "max_abs_mn": 2.0}`
- Golden: 3/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| BAMLC0A0CM | Daily, Close | 785 | 2023-11-06 | 2026-11-04 | — | short_history |
| BAMLH0A0HYM2 | Daily, Close | 786 | 2023-11-06 | 2026-11-04 | — | short_history |
| CPIAUCSL | Monthly | 956 | 1947-01-01 | 2026-09-01 | — | gaps |
| CPILFESL | Monthly | 836 | 1957-01-01 | 2026-09-01 | — | gaps |
| DEXJPUS | Daily | 13,994 | 1971-01-04 | 2026-10-30 | — | gaps |
| DEXUSEU | Daily | 6,979 | 1999-01-04 | 2026-10-30 | — | — |
| DFF | Daily, 7-Day | 26,424 | 1954-07-01 | 2026-11-03 | — | — |
| DGS10 | Daily | 16,195 | 1962-01-02 | 2026-11-03 | — | — |
| DGS2 | Daily | 12,603 | 1976-06-01 | 2026-11-03 | — | — |
| DGS30 | Daily | 12,425 | 1977-02-15 | 2026-11-03 | — | — |
| DGS5 | Daily | 16,195 | 1962-01-02 | 2026-11-03 | — | — |
| DTB3 | Daily | 18,201 | 1954-01-04 | 2026-11-03 | — | — |
| DTWEXBGS | Daily | 5,222 | 2006-01-02 | 2026-10-30 | — | — |
| GDP | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| GDPC1 | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| HOUST | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| ICSA | Weekly, Ending Saturday | 3,122 | 1967-01-07 | 2026-10-31 | — | — |
| INDPRO | Monthly | 1,293 | 1919-01-01 | 2026-09-01 | — | — |
| IORB | Daily, 7-Day | 1,926 | 2021-07-29 | 2026-11-05 | — | — |
| IRLTLT01JPM156N | Monthly | 453 | 1989-01-01 | 2026-09-01 | — | — |
| PAYEMS | Monthly | 1,053 | 1939-01-01 | 2026-09-01 | — | — |
| PCEPI | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| PCEPILFE | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| RRPONTSYD | Daily | 3,361 | 2003-02-07 | 2026-11-04 | — | gaps |
| RSAFS | Monthly | 417 | 1992-01-01 | 2026-09-01 | — | — |
| T10Y2Y | Daily | 12,604 | 1976-06-01 | 2026-11-04 | — | — |
| T10YIE | Daily | 5,965 | 2003-01-02 | 2026-11-04 | — | — |
| TLAACBW027SBOG | Weekly, Ending Wednesday | 2,808 | 1973-01-03 | 2026-10-21 | — | — |
| TREAS10Y | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| TREAS15 | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| TREAS1590 | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| TREAS1T5 | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| TREAS5T10 | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| TREAS911Y | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| TREAST | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| UNRATE | Monthly | 944 | 1948-01-01 | 2026-09-01 | — | gaps |
| VIXCLS | Daily, Close | 9,310 | 1990-01-02 | 2026-11-04 | — | — |
| VXVCLS | Daily, Close | 4,760 | 2007-12-04 | 2026-11-04 | — | — |
| WALCL | Weekly, As of Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| WRESBAL | Weekly, Ending Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
| WTREGEN | Weekly, Ending Wednesday | 1,246 | 2002-12-18 | 2026-10-28 | — | — |
