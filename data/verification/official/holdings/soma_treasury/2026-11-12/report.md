# NY Fed SOMA Treasury holdings verification — 2026-11-12

**Status: WARN** — 359,507 holdings rows on 1,218 as-of dates, 2003-07-09 to 2026-11-04; 2,589 securities

- FAIL: `{}`
- WARN: `{"L3_par_zero": {"rows": 2, "sample": ["2011-11-23 912828QS2", "2011-12-14 912828BD1"]}, "L3_issue_share": {"rows": 6, "sample": ["2005-01-12 912810DS4", "2011-01-19 912795X89", "2011-01-26 912795X97", "2011-01-26 912795Y21", "2012-11-21 912810FD5", "2012-11-21 912810FH6"]}, "L3_inflation_not_itemised": {"dates": 192, "sample": ["2003-07-09", "2003-07-16", "2003-07-23", "2003-07-30", "2003-08-06", "2003-08-13", "2003-08-20", "2003-08-27", "2003-09-03", "2003-09-10"], "last": "2007-03-07"}, "L5_h41": {"dates": 4, "last": "2003-08-27", "max_rel": 0.000843}}`
- Golden (H.4.1 releases): 3/3 pass
- Second source (H.4.1 via FRED TREAST): 1,218 dates compared, median gap 0.000010%, largest 0.0843%; 4 over 0.05%, 0 over 0.5%, 0 with no H.4.1 value
- API weighted-average maturity: 60 dates sampled, 0 off by more than 0.011y, 0 not fetched
- Change-from-prior-week identity holds on 99.99% of rows

Known limitations:
- available_at applies today's publication practice (next federal business day, 17:00 ET) to the whole history; real-time availability of the security-level file in 2003-2009 is not verified
- per-security inflation compensation is not itemised on the earliest dates

| Security type | Rows |
|---|---|
| Bills | 24,396 |
| FRNs | 3,918 |
| NotesBonds | 290,096 |
| TIPS | 41,097 |
