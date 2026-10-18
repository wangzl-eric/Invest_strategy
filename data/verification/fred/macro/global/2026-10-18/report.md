# FRED macro verification — 2026-10-18

**Status: WARN** — 177,410 observations, 31 series

- Dataset-level FAIL: `{}`
- Dataset-level WARN: `{}`
- L5 T10Y2Y = DGS10 − DGS2: `{"dates": 12590, "within_0.011": 0.9998411437648927, "max_abs": 0.02000000000000024}`
- L5 ZQ expiry settle vs DFF: `{"contracts": 107, "within_0.5bp": 1.0, "max_abs_bp": 0.36290322580612155}`
- Golden: 3/3 pass

| series | frequency | obs | first | last | FAIL | WARN |
|---|---|---|---|---|---|---|
| BAMLC0A0CM | Daily, Close | 785 | 2023-10-17 | 2026-10-15 | — | short_history |
| BAMLH0A0HYM2 | Daily, Close | 786 | 2023-10-17 | 2026-10-15 | — | short_history |
| CPIAUCSL | Monthly | 956 | 1947-01-01 | 2026-09-01 | — | gaps |
| CPILFESL | Monthly | 836 | 1957-01-01 | 2026-09-01 | — | gaps |
| DEXJPUS | Daily | 13,980 | 1971-01-04 | 2026-10-09 | — | gaps |
| DEXUSEU | Daily | 6,965 | 1999-01-04 | 2026-10-09 | — | — |
| DFF | Daily, 7-Day | 26,405 | 1954-07-01 | 2026-10-15 | — | — |
| DGS10 | Daily | 16,182 | 1962-01-02 | 2026-10-15 | — | — |
| DGS2 | Daily | 12,590 | 1976-06-01 | 2026-10-15 | — | — |
| DGS30 | Daily | 12,412 | 1977-02-15 | 2026-10-15 | — | — |
| DGS5 | Daily | 16,182 | 1962-01-02 | 2026-10-15 | — | — |
| DTB3 | Daily | 18,188 | 1954-01-04 | 2026-10-15 | — | — |
| DTWEXBGS | Daily | 5,208 | 2006-01-02 | 2026-10-09 | — | — |
| GDP | Quarterly | 318 | 1947-01-01 | 2026-04-01 | — | — |
| GDPC1 | Quarterly | 318 | 1947-01-01 | 2026-04-01 | — | — |
| HOUST | Monthly | 812 | 1959-01-01 | 2026-08-01 | — | — |
| ICSA | Weekly, Ending Saturday | 3,119 | 1967-01-07 | 2026-10-10 | — | — |
| INDPRO | Monthly | 1,293 | 1919-01-01 | 2026-09-01 | — | — |
| IORB | Daily, 7-Day | 1,909 | 2021-07-29 | 2026-10-19 | — | future_dated |
| IRLTLT01JPM156N | Monthly | 453 | 1989-01-01 | 2026-09-01 | — | — |
| PAYEMS | Monthly | 1,053 | 1939-01-01 | 2026-09-01 | — | — |
| PCEPI | Monthly | 812 | 1959-01-01 | 2026-08-01 | — | — |
| PCEPILFE | Monthly | 812 | 1959-01-01 | 2026-08-01 | — | — |
| RRPONTSYD | Daily | 3,348 | 2003-02-07 | 2026-10-16 | — | gaps |
| RSAFS | Monthly | 417 | 1992-01-01 | 2026-09-01 | — | — |
| T10Y2Y | Daily | 12,591 | 1976-06-01 | 2026-10-16 | — | — |
| T10YIE | Daily | 5,952 | 2003-01-02 | 2026-10-16 | — | — |
| UNRATE | Monthly | 944 | 1948-01-01 | 2026-09-01 | — | gaps |
| VIXCLS | Daily, Close | 9,296 | 1990-01-02 | 2026-10-15 | — | — |
| WALCL | Weekly, As of Wednesday | 1,244 | 2002-12-18 | 2026-10-14 | — | — |
| WTREGEN | Weekly, Ending Wednesday | 1,244 | 2002-12-18 | 2026-10-14 | — | — |
