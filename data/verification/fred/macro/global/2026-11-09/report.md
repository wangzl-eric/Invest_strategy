# FRED macro verification — 2026-11-09

**Status: WARN** — 205,708 observations, 43 series

- Dataset-level FAIL: `{}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `{"dates": 12605, "within_0.011": 0.9998413328044427, "max_abs": 0.02000000000000024}`
- L5 ZQ expiry settle vs DFF: `{"contracts": 107, "within_0.5bp": 1.0, "max_abs_bp": 0.36290322580612155}`
- L5 H.4.1 buckets = TREAST: `{"weeks": 1247, "within_tolerance": 1.0, "max_abs_mn": 2.0}`
- Golden: 3/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| BAA10Y | Daily | 10,212 | 1986-01-02 | 2026-11-05 | — | — |
| BAMLC0A0CM | Daily, Close | 785 | 2023-11-07 | 2026-11-05 | — | short_history |
| BAMLH0A0HYM2 | Daily, Close | 786 | 2023-11-07 | 2026-11-05 | — | short_history |
| CPIAUCSL | Monthly | 956 | 1947-01-01 | 2026-09-01 | — | gaps |
| CPILFESL | Monthly | 836 | 1957-01-01 | 2026-09-01 | — | gaps |
| DEXJPUS | Daily | 13,994 | 1971-01-04 | 2026-10-30 | — | gaps |
| DEXUSEU | Daily | 6,979 | 1999-01-04 | 2026-10-30 | — | — |
| DFF | Daily, 7-Day | 26,426 | 1954-07-01 | 2026-11-05 | — | — |
| DGS10 | Daily | 16,197 | 1962-01-02 | 2026-11-05 | — | — |
| DGS2 | Daily | 12,605 | 1976-06-01 | 2026-11-05 | — | — |
| DGS30 | Daily | 12,427 | 1977-02-15 | 2026-11-05 | — | — |
| DGS5 | Daily | 16,197 | 1962-01-02 | 2026-11-05 | — | — |
| DTB3 | Daily | 18,203 | 1954-01-04 | 2026-11-05 | — | — |
| DTWEXBGS | Daily | 5,222 | 2006-01-02 | 2026-10-30 | — | — |
| GDP | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| GDPC1 | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| HOUST | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| ICSA | Weekly, Ending Saturday | 3,122 | 1967-01-07 | 2026-10-31 | — | — |
| INDPRO | Monthly | 1,293 | 1919-01-01 | 2026-09-01 | — | — |
| IORB | Daily, 7-Day | 1,930 | 2021-07-29 | 2026-11-09 | — | — |
| IRLTLT01JPM156N | Monthly | 453 | 1989-01-01 | 2026-09-01 | — | — |
| NCBEILQ027S | Quarterly, End of Period | 305 | 1945-10-01 | 2026-04-01 | — | gaps |
| PAYEMS | Monthly | 1,054 | 1939-01-01 | 2026-10-01 | — | — |
| PCEPI | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| PCEPILFE | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| RRPONTSYD | Daily | 3,363 | 2003-02-07 | 2026-11-06 | — | gaps |
| RSAFS | Monthly | 417 | 1992-01-01 | 2026-09-01 | — | — |
| T10Y2Y | Daily | 12,606 | 1976-06-01 | 2026-11-06 | — | — |
| T10YIE | Daily | 5,967 | 2003-01-02 | 2026-11-06 | — | — |
| TLAACBW027SBOG | Weekly, Ending Wednesday | 2,809 | 1973-01-03 | 2026-10-28 | — | — |
| TREAS10Y | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| TREAS15 | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| TREAS1590 | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| TREAS1T5 | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| TREAS5T10 | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| TREAS911Y | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| TREAST | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| UNRATE | Monthly | 945 | 1948-01-01 | 2026-10-01 | — | gaps |
| VIXCLS | Daily, Close | 9,311 | 1990-01-02 | 2026-11-05 | — | — |
| VXVCLS | Daily, Close | 4,761 | 2007-12-04 | 2026-11-05 | — | — |
| WALCL | Weekly, As of Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| WRESBAL | Weekly, Ending Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
| WTREGEN | Weekly, Ending Wednesday | 1,247 | 2002-12-18 | 2026-11-04 | — | — |
