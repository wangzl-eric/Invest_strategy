# Verification: `pysystemtrade/futures_chain/pst/native` (2026-12-12)

**Status: WARN** (PASS 12, WARN 9, FAIL 0, SKIP 0)

| Status | Level | Check | Detail |
|---|---|---|---|
| PASS | L0 | `manifest` | {"status": "success", "stamp": "20261211T170710Z"} |
| PASS | L0 | `raw_sha256` | {"files": 792, "changed_or_missing": []} |
| PASS | L0 | `rows_adjusted` | {"clean": 7248713, "manifest": 7248713} |
| PASS | L0 | `rows_multiple` | {"clean": 7249183, "manifest": 7249183} |
| PASS | L0 | `rows_roll_calendar` | {"clean": 27912, "manifest": 27912} |
| PASS | L0 | `rows_fx` | {"clean": 95818, "manifest": 95818} |
| PASS | L1 | `unique_instrument_ts` | {"adjusted": 0, "multiple": 0, "roll_calendar": 0, "fx": 0} |
| PASS | L1 | `prices_finite` | {"adjusted": 0, "multiple": 0, "fx": 0} |
| PASS | L1 | `contracts_yyyymmdd` | {"bad": 0} |
| PASS | L2 | `adjusted_have_multiple` | {"instruments": 252, "without_multiple": []} |
| PASS | L2 | `adjusted_ts_in_multiple` | {"median_share": 1.0, "lowest_share": 1.0} |
| WARN | L3 | `price_not_positive` | {"rows": 5, "instruments": ["HANGENT_mini", "MSCITAIWAN"]} |
| PASS | L6 | `panama_identity` | {"instruments": 252, "agreeing": 252, "rows_compared": 7009858, "worst": [{"instrument": "AEX", "share": 1.0}, {"instrument": "AEX_mini", "share": 1.0}, {"instrument": "ALUMINIUM", "share": 1.0}, {"instrument": "ALUMINIUM_LME", "share": 1.0}, {"instrument": "AUD", "share": 1.0}]} |
| WARN | L6 | `roll_calendar_agreement` | {"switches": 28227, "matched": 24551, "share": 0.8697700782938321, "first_unmatched": ["AEX 2020-12-11 20201200->20210100", "AEX 2021-01-11 20210100->20210200", "AEX 2021-02-10 20210200->20210300", "AEX 2021-03-15 20210300->20210400", "AEX 2021-04-12 20210400->20210500", "AEX 2021-05-14 20210500->20210600", "AEX 2021-06-10 20210600->20210700", "AEX 2021-07-14 20210700->20210800", "AEX 2021-08-23 20210800->20210900", "AEX 2021-09-13 20210900->20211000"]} |
| WARN | L5 | `settles_US10_vs_ZN` | {"sessions": 3458, "first": "2010-06-07", "last": "2024-03-28", "median_ticks": 2.0, "p95_ticks": 15.0, "share_within_1_tick": 0.4826489300173511, "mapping": "confirmed"} |
| WARN | L5 | `settles_US5_vs_ZF` | {"sessions": 3458, "first": "2010-06-07", "last": "2024-03-28", "median_ticks": 2.0, "p95_ticks": 18.0, "share_within_1_tick": 0.473395026026605, "mapping": "ASSUMED"} |
| WARN | L5 | `settles_US2_vs_ZT` | {"sessions": 3464, "first": "2010-06-07", "last": "2024-03-28", "median_ticks": 1.1199999999989814, "p95_ticks": 15.668000000000022, "share_within_1_tick": 0.49855658198614317, "mapping": "ASSUMED"} |
| WARN | L5 | `settles_GOLD_vs_GC` | {"sessions": 3457, "first": "2010-06-07", "last": "2024-03-28", "median_ticks": 10.0, "p95_ticks": 93.99999999999909, "share_within_1_tick": 0.3147237489152444, "mapping": "ASSUMED"} |
| WARN | L5 | `settles_CRUDE_W_vs_CL` | {"sessions": 1335, "first": "2010-06-07", "last": "2023-09-21", "median_ticks": 7.9999999999998295, "p95_ticks": 95.30000000000018, "share_within_1_tick": 0.3595505617977528, "mapping": "ASSUMED"} |
| WARN | L5 | `settles_CORN_vs_ZC` | {"sessions": 2036, "first": "2010-06-07", "last": "2024-03-28", "median_ticks": 1.0, "p95_ticks": 15.0, "share_within_1_tick": 0.6080550098231827, "mapping": "ASSUMED"} |
| WARN | L5 | `settles_SP500_vs_ES` | {"sessions": 3459, "first": "2010-06-07", "last": "2024-03-28", "median_ticks": 3.0, "p95_ticks": 99.09999999999991, "share_within_1_tick": 0.3642671292281006, "mapping": "ASSUMED"} |

SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).
