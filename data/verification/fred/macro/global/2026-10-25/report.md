# FRED macro verification — 2026-10-25

**Status: WARN** — 182,236 observations, 32 series

- Dataset-level FAIL: `{}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `{"dates": 12595, "within_0.011": 0.9998412068281064, "max_abs": 0.02000000000000024}`
- L5 ZQ expiry settle vs DFF: `{"contracts": 107, "within_0.5bp": 1.0, "max_abs_bp": 0.36290322580612155}`
- Golden: 3/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| BAMLC0A0CM | Daily, Close | 785 | 2023-10-24 | 2026-10-22 | — | short_history |
| BAMLH0A0HYM2 | Daily, Close | 786 | 2023-10-24 | 2026-10-22 | — | short_history |
| CPIAUCSL | Monthly | 956 | 1947-01-01 | 2026-09-01 | — | gaps |
| CPILFESL | Monthly | 836 | 1957-01-01 | 2026-09-01 | — | gaps |
| DEXJPUS | Daily | 13,984 | 1971-01-04 | 2026-10-16 | — | gaps |
| DEXUSEU | Daily | 6,969 | 1999-01-04 | 2026-10-16 | — | — |
| DFF | Daily, 7-Day | 26,412 | 1954-07-01 | 2026-10-22 | — | — |
| DGS10 | Daily | 16,187 | 1962-01-02 | 2026-10-22 | — | — |
| DGS2 | Daily | 12,595 | 1976-06-01 | 2026-10-22 | — | — |
| DGS30 | Daily | 12,417 | 1977-02-15 | 2026-10-22 | — | — |
| DGS5 | Daily | 16,187 | 1962-01-02 | 2026-10-22 | — | — |
| DTB3 | Daily | 18,193 | 1954-01-04 | 2026-10-22 | — | — |
| DTWEXBGS | Daily | 5,212 | 2006-01-02 | 2026-10-16 | — | — |
| GDP | Quarterly | 318 | 1947-01-01 | 2026-04-01 | — | — |
| GDPC1 | Quarterly | 318 | 1947-01-01 | 2026-04-01 | — | — |
| HOUST | Monthly | 813 | 1959-01-01 | 2026-09-01 | — | — |
| ICSA | Weekly, Ending Saturday | 3,120 | 1967-01-07 | 2026-10-17 | — | — |
| INDPRO | Monthly | 1,293 | 1919-01-01 | 2026-09-01 | — | — |
| IORB | Daily, 7-Day | 1,916 | 2021-07-29 | 2026-10-26 | — | future_dated |
| IRLTLT01JPM156N | Monthly | 453 | 1989-01-01 | 2026-09-01 | — | — |
| PAYEMS | Monthly | 1,053 | 1939-01-01 | 2026-09-01 | — | — |
| PCEPI | Monthly | 812 | 1959-01-01 | 2026-08-01 | — | — |
| PCEPILFE | Monthly | 812 | 1959-01-01 | 2026-08-01 | — | — |
| RRPONTSYD | Daily | 3,353 | 2003-02-07 | 2026-10-23 | — | gaps |
| RSAFS | Monthly | 417 | 1992-01-01 | 2026-09-01 | — | — |
| T10Y2Y | Daily | 12,596 | 1976-06-01 | 2026-10-23 | — | — |
| T10YIE | Daily | 5,957 | 2003-01-02 | 2026-10-23 | — | — |
| UNRATE | Monthly | 944 | 1948-01-01 | 2026-09-01 | — | gaps |
| VIXCLS | Daily, Close | 9,301 | 1990-01-02 | 2026-10-22 | — | — |
| VXVCLS | Daily, Close | 4,751 | 2007-12-04 | 2026-10-22 | — | — |
| WALCL | Weekly, As of Wednesday | 1,245 | 2002-12-18 | 2026-10-21 | — | — |
| WTREGEN | Weekly, Ending Wednesday | 1,245 | 2002-12-18 | 2026-10-21 | — | — |
