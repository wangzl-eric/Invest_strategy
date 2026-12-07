# Verification — official/positions/cftc_cot/native (2026-12-07)

**Status: WARN** · 63 raw files · ingest 2026-12-07T02:22:53.181147+00:00

## FAIL
- none

## WARN
- L2 legacy: 4771 gaps between a market's reports outside 5-9 days since 1992-10
- L3 legacy: 1598 rows off the identity by 1-2 contracts (rounding)
- L2 disaggregated: 3229 gaps between a market's reports outside 5-9 days since 1992-10
- L2 financial: 728 gaps between a market's reports outside 5-9 days since 1992-10
- L6 no golden values typed by hand; the L5 read-back of the public API stands in

## By report

| report | rows | markets | first | last | not Tuesday (all / since 1992-10) | gaps outside 5-9 d | API values |
|---|---|---|---|---|---|---|---|
| legacy | 293,429 | 966 | 1986-01-15 | 2026-12-01 | 10671 / 3092 | 4771 (1.68%) | 60 |
| disaggregated | 188,162 | 664 | 2006-06-13 | 2026-12-01 | 2012 / 2012 | 3229 (1.72%) | 27 |
| financial | 47,706 | 149 | 2006-06-13 | 2026-12-01 | 564 / 564 | 728 (1.53%) | 18 |
