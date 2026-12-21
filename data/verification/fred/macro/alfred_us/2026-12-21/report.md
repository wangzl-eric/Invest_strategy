# ALFRED vintages verification (fred/macro/alfred_us/native) — 2026-12-21

**Status: WARN** — 87,128 published values, 16 series

- Dataset-level FAIL: `{}`
- Golden first prints of April 2020: 9/9 pass

| series | side | observations | first | real time from | release day (median, max) | FAIL | WARN |
|---|---|---|---|---|---|---|---|
| UMCSENT | soft | 679 | 1952-11-01 | 1998-08-01 | 27.0, 57 | — | gaps |
| GACDFSA066MSFRBPHI | soft | 704 | 1968-05-01 | 2015-05-01 | 17.0, 48 | — | real_time_starts_late |
| NOCDFSA066MSFRBPHI | soft | 704 | 1968-05-01 | 2015-05-01 | 17.0, 48 | — | real_time_starts_late |
| GACDISA066MSFRBNY | soft | 306 | 2001-07-01 | 2014-04-01 | 14.0, 17 | — | real_time_starts_late |
| NOCDISA066MSFRBNY | soft | 306 | 2001-07-01 | 2014-04-01 | 14.0, 17 | — | real_time_starts_late |
| BACTSAMFRBDAL | soft | 270 | 2004-06-01 | 2016-02-01 | 27.0, 60 | — | real_time_starts_late |
| GACDFNA066MNFRBPHI | soft | 704 | 1968-05-01 | 2015-05-01 | 17.0, 48 | — | real_time_starts_late |
| NOCDFNA066MNFRBPHI | soft | 704 | 1968-05-01 | 2015-05-01 | 17.0, 48 | — | real_time_starts_late |
| GACDINA066MNFRBNY | soft | 306 | 2001-07-01 | 2014-04-01 | 14.0, 17 | — | real_time_starts_late |
| NOCDINA066MNFRBNY | soft | 306 | 2001-07-01 | 2014-04-01 | 14.0, 17 | — | real_time_starts_late |
| BACTUAMFRBDAL | soft | 270 | 2004-06-01 | 2016-02-01 | 27.0, 60 | — | real_time_starts_late |
| PAYEMS | hard | 1,055 | 1939-01-01 | 1955-05-01 | 35.0, 80 | — | — |
| INDPRO | hard | 1,295 | 1919-01-01 | 1927-01-01 | 45.0, 93 | — | — |
| RSAFS | hard | 419 | 1992-01-01 | 2001-06-01 | 44.0, 85 | — | — |
| HOUST | hard | 815 | 1959-01-01 | 1960-07-01 | 47.0, 130 | — | — |
| DGORDER | hard | 417 | 1992-02-01 | 1999-07-01 | 55.0, 86 | — | — |

| golden | month | kind | want | got | published | pass |
|---|---|---|---|---|---|---|
| PAYEMS | 2020-04-01 | change | -20500.0 | -20500.0 | 2020-05-08 | True |
| INDPRO | 2020-04-01 | change_pct | -11.2 | -11.248 | 2020-05-15 | True |
| RSAFS | 2020-04-01 | change_pct | -16.4 | -16.45 | 2020-05-15 | True |
| HOUST | 2020-04-01 | level | 891.0 | 891.0 | 2020-05-19 | True |
| DGORDER | 2020-04-01 | change_pct | -17.2 | -17.229 | 2020-05-28 | True |
| GACDFSA066MSFRBPHI | 2020-04-01 | level | -56.6 | -56.6 | 2020-04-16 | True |
| GACDISA066MSFRBNY | 2020-04-01 | level | -78.2 | -78.2 | 2020-04-15 | True |
| BACTSAMFRBDAL | 2020-04-01 | level | -73.7 | -73.7 | 2020-04-27 | True |
| UMCSENT | 2020-04-01 | level | 71.8 | 71.8 | 2020-04-24 | True |
