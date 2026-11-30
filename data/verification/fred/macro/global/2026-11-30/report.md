# FRED macro verification — 2026-11-30

**Status: WARN** — 212,499 observations, 45 series

- Dataset-level FAIL: `{}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `{"dates": 12618, "within_0.011": 0.9998414962751625, "max_abs": 0.02000000000000024}`
- L5 ZQ expiry settle vs DFF: `{"contracts": 107, "within_0.5bp": 1.0, "max_abs_bp": 0.36290322580612155}`
- L5 H.4.1 buckets = TREAST: `{"weeks": 1250, "within_tolerance": 1.0, "max_abs_mn": 2.0}`
- Golden: 3/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| BAA10Y | Daily | 10,224 | 1986-01-02 | 2026-11-24 | — | — |
| BAMLC0A0CM | Daily, Close | 785 | 2023-11-28 | 2026-11-26 | — | short_history |
| BAMLH0A0HYM2 | Daily, Close | 786 | 2023-11-28 | 2026-11-26 | — | short_history |
| CPIAUCSL | Monthly | 957 | 1947-01-01 | 2026-10-01 | — | gaps |
| CPILFESL | Monthly | 837 | 1957-01-01 | 2026-10-01 | — | gaps |
| DEXJPUS | Daily | 14,008 | 1971-01-04 | 2026-11-20 | — | gaps |
| DEXUSEU | Daily | 6,993 | 1999-01-04 | 2026-11-20 | — | — |
| DFF | Daily, 7-Day | 26,447 | 1954-07-01 | 2026-11-26 | — | — |
| DFII10 | Daily | 5,979 | 2003-01-02 | 2026-11-25 | — | — |
| DGS10 | Daily | 16,210 | 1962-01-02 | 2026-11-25 | — | — |
| DGS2 | Daily | 12,618 | 1976-06-01 | 2026-11-25 | — | — |
| DGS30 | Daily | 12,440 | 1977-02-15 | 2026-11-25 | — | — |
| DGS5 | Daily | 16,210 | 1962-01-02 | 2026-11-25 | — | — |
| DTB3 | Daily | 18,216 | 1954-01-04 | 2026-11-25 | — | — |
| DTWEXBGS | Daily | 5,236 | 2006-01-02 | 2026-11-20 | — | — |
| EXPINF10YR | Monthly | 539 | 1982-01-01 | 2026-11-01 | — | — |
| GDP | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| GDPC1 | Quarterly | 319 | 1947-01-01 | 2026-07-01 | — | — |
| HOUST | Monthly | 814 | 1959-01-01 | 2026-10-01 | — | — |
| ICSA | Weekly, Ending Saturday | 3,125 | 1967-01-07 | 2026-11-21 | — | — |
| INDPRO | Monthly | 1,294 | 1919-01-01 | 2026-10-01 | — | — |
| IORB | Daily, 7-Day | 1,951 | 2021-07-29 | 2026-11-30 | — | — |
| IRLTLT01JPM156N | Monthly | 454 | 1989-01-01 | 2026-10-01 | — | — |
| NCBEILQ027S | Quarterly, End of Period | 305 | 1945-10-01 | 2026-04-01 | — | gaps |
| PAYEMS | Monthly | 1,054 | 1939-01-01 | 2026-10-01 | — | — |
| PCEPI | Monthly | 814 | 1959-01-01 | 2026-10-01 | — | — |
| PCEPILFE | Monthly | 814 | 1959-01-01 | 2026-10-01 | — | — |
| RRPONTSYD | Daily | 3,376 | 2003-02-07 | 2026-11-27 | — | gaps |
| RSAFS | Monthly | 418 | 1992-01-01 | 2026-10-01 | — | — |
| T10Y2Y | Daily | 12,619 | 1976-06-01 | 2026-11-27 | — | — |
| T10YIE | Daily | 5,980 | 2003-01-02 | 2026-11-27 | — | — |
| TLAACBW027SBOG | Weekly, Ending Wednesday | 2,812 | 1973-01-03 | 2026-11-18 | — | — |
| TREAS10Y | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| TREAS15 | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| TREAS1590 | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| TREAS1T5 | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| TREAS5T10 | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| TREAS911Y | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| TREAST | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| UNRATE | Monthly | 945 | 1948-01-01 | 2026-10-01 | — | gaps |
| VIXCLS | Daily, Close | 9,326 | 1990-01-02 | 2026-11-26 | — | — |
| VXVCLS | Daily, Close | 4,775 | 2007-12-04 | 2026-11-25 | — | — |
| WALCL | Weekly, As of Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| WRESBAL | Weekly, Ending Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
| WTREGEN | Weekly, Ending Wednesday | 1,250 | 2002-12-18 | 2026-11-25 | — | — |
