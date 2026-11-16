# EIA NYMEX energy futures history verification — 2026-11-16

**Status: WARN** — 121,719 rows, 1980-01-02 to 2024-04-05, 16 series

- FAIL: `{}`
- WARN: `{"L2_gaps": {"rows": 316, "sample": ["1986-12-01 CL1", "2005-03-22 CL1", "2006-07-06 CL1", "1986-12-03 CL2", "1986-12-30 CL2", "1994-11-29 CL2", "1996-01-25 CL2", "1997-12-01 CL2", "1998-02-17 CL2", "2000-07-05 CL2"], "by_series": {"CL1": 3, "CL2": 11, "CL3": 4, "CL4": 14, "HO1": 90, "HO2": 74, "HO3": 52, "HO4": 45, "NG1": 3, "NG2": 3, "NG3": 7, "NG4": 7, "RB3": 2, "RB4": 1}, "longest_days": 15}, "L2_stale": "latest session 2024-04-05 is 955 days before the run", "L3_daily_move": {"rows": 24, "sample": ["1991-01-17 CL1", "2020-04-20 CL1", "2020-04-22 CL1", "2020-04-30 CL1", "1991-01-17 CL2", "2020-04-21 CL2", "2020-04-22 CL2", "1991-01-17 CL3", "2020-04-21 CL3", "2020-04-22 CL3", "1991-01-17 HO1", "1991-01-17 HO3", "1995-12-22 NG1", "2003-02-24 NG1", "2006-09-28 NG1", "2009-09-29 NG1", "2022-01-27 NG1", "2022-01-28 NG1", "2009-08-28 NG2", "2000-12-28 NG3"]}, "L3_curve_ratio": {"rows": 1, "sample": ["2020-04-21 CL4"]}, "L5_eia_not_in_chain": {"CL1": 16, "CL2": 16, "CL3": 16, "CL4": 16, "NG1": 24, "NG2": 23, "NG3": 23, "NG4": 23}, "L5_chain_not_in_eia": {"CL1": 23, "CL2": 21, "CL3": 22, "CL4": 23, "NG1": 28, "NG2": 26, "NG3": 26, "NG4": 25}, "L5_no_second_source": ["HO", "RB"]}`
- Known answers: 5/5 pass

Known limitations:
- the source is frozen: EIA stopped publishing these series and every one ends on 2024-04-05 (history only, no live updates)
- available_at is the settlement's availability (18:00 New York time on the session date), not the EIA file's, which appeared days later
- heating oil and RBOB have no second source in the lake; crude and natural gas are checked against the CME chain only from 2010-06
- 'contract k' is EIA's nearby numbering; its roll dates before 2010 are not independently checked

| Series | First | Last | Rows |
|---|---|---|---|
| CL1 | 1983-04-04 | 2024-04-05 | 10,183 |
| CL2 | 1985-01-02 | 2024-04-05 | 9,594 |
| CL3 | 1983-03-30 | 2024-04-05 | 10,219 |
| CL4 | 1985-01-02 | 2024-04-05 | 9,551 |
| HO1 | 1980-01-02 | 2024-04-05 | 9,894 |
| HO2 | 1994-02-02 | 2024-04-05 | 6,746 |
| HO3 | 1980-01-02 | 2024-04-05 | 10,199 |
| HO4 | 1994-01-14 | 2024-04-05 | 6,957 |
| NG1 | 1994-01-13 | 2024-04-05 | 7,496 |
| NG2 | 1994-01-12 | 2024-04-05 | 7,500 |
| NG3 | 1994-01-19 | 2024-04-05 | 7,452 |
| NG4 | 1993-12-20 | 2024-04-05 | 7,453 |
| RB1 | 2005-10-03 | 2024-04-05 | 4,609 |
| RB2 | 2005-10-03 | 2024-04-05 | 4,618 |
| RB3 | 2005-10-03 | 2024-04-05 | 4,625 |
| RB4 | 2005-10-03 | 2024-04-05 | 4,623 |

Second source (CME chain in the lake, EIA contract k = chain rank k-1):

| Series | Window | Common | Within tolerance | Largest gap | EIA not in chain | Chain not in EIA |
|---|---|---|---|---|---|---|
| CL1 | 2010-06-07 to 2024-04-05 | 3,466 | 99.94% | 0.88 | 16 | 23 |
| CL2 | 2010-06-07 to 2024-04-05 | 3,468 | 100.00% | 0.0 | 16 | 21 |
| CL3 | 2010-06-07 to 2024-04-05 | 3,467 | 100.00% | 0.0 | 16 | 22 |
| CL4 | 2010-06-07 to 2024-04-05 | 3,466 | 100.00% | 0.0 | 16 | 23 |
| NG1 | 2010-06-07 to 2024-04-05 | 3,460 | 100.00% | 0.005 | 24 | 28 |
| NG2 | 2010-06-07 to 2024-04-05 | 3,463 | 100.00% | 0.005 | 23 | 26 |
| NG3 | 2010-06-07 to 2024-04-05 | 3,463 | 100.00% | 0.005 | 23 | 26 |
| NG4 | 2010-06-07 to 2024-04-05 | 3,464 | 100.00% | 0.005 | 23 | 25 |
