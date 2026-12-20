# Verification: `yfinance/bars/vix_etp/1d` (2026-12-13)

**Status: FAIL** (PASS 16, WARN 15, FAIL 1, SKIP 0)

| Status | Level | Check | Detail |
|---|---|---|---|
| PASS | L0 | `dataset` |  |
| WARN | L1 | `generic_VIXY` | {"sessions": 4009, "first": "2011-01-04", "last": "2026-12-11", "fail": {}, "warn": {"big_move": 7}} |
| PASS | L1 | `generic_VIXM` | {"sessions": 4009, "first": "2011-01-04", "last": "2026-12-11", "fail": {}, "warn": {}} |
| WARN | L1 | `generic_VXX` | {"sessions": 2233, "first": "2018-01-25", "last": "2026-12-11", "fail": {}, "warn": {"big_move": 6}} |
| WARN | L1 | `generic_VXZ` | {"sessions": 2233, "first": "2018-01-25", "last": "2026-12-11", "fail": {}, "warn": {"stale_close_run": true}} |
| WARN | L1 | `generic_SVXY` | {"sessions": 3820, "first": "2011-10-04", "last": "2026-12-11", "fail": {}, "warn": {"big_move": 3}} |
| WARN | L1 | `generic_UVXY` | {"sessions": 3820, "first": "2011-10-04", "last": "2026-12-11", "fail": {}, "warn": {"big_move": 41}} |
| PASS | L0 | `all_six_products` | {"missing": []} |
| WARN | L5 | `VIXY_tracks_index` | {"periods": [{"leverage": 1.0, "days": 3481, "corr": 0.9698988561773199, "slope": 0.9497876025389689}], "days_left_out_index_move_over_20pct": 17, "settled_15_min_after_the_close": {"days": 1950, "corr": 0.9481909878925641, "gap_sd_pct": 1.3058565140697473}, "settled_at_the_close": {"days": 1531, "corr": 0.9971738334023638, "gap_sd_pct": 0.31055737443101544}} |
| PASS | L5 | `VIXY_volume` | {"rounded_away_until": null, "sessions_without_a_trade": {}} |
| PASS | L5 | `VIXY_split_days` | {"splits_compared": {"2013-06-10": 0.2, "2016-07-25": 0.2, "2017-07-17": 0.25, "2021-05-26": 0.25, "2023-06-23": 0.2, "2024-11-07": 0.25}, "splits_outside_the_comparison": 0, "worst_gap": 0.01655386516237467} |
| PASS | L5 | `VIXY_unexplained_days` | {"days": [], "count": 0} |
| WARN | L5 | `VXX_tracks_index` | {"periods": [{"leverage": 1.0, "days": 2217, "corr": 0.9618232437921653, "slope": 0.943181454267071}], "days_left_out_index_move_over_20pct": 15, "settled_15_min_after_the_close": {"days": 686, "corr": 0.9382405377871279, "gap_sd_pct": 1.5893477433041214}, "settled_at_the_close": {"days": 1531, "corr": 0.9758770882226747, "gap_sd_pct": 0.8980093525531154}} |
| WARN | L5 | `VXX_volume` | {"rounded_away_until": null, "sessions_without_a_trade": {"2018": 3}} |
| PASS | L5 | `VXX_split_days` | {"splits_compared": {"2021-04-23": 0.25, "2023-03-07": 0.25, "2024-07-24": 0.25}, "splits_outside_the_comparison": 0, "worst_gap": 0.005146664239919829} |
| PASS | L5 | `VXX_unexplained_days` | {"days": [], "count": 0} |
| WARN | L5 | `SVXY_tracks_index` | {"periods": [{"leverage": -1.0, "days": 1284, "corr": 0.9407514317221034, "slope": -0.900978165002664}, {"leverage": -0.5, "days": 2197, "corr": 0.9796999376629856, "slope": -0.48836745649346786}], "days_left_out_index_move_over_20pct": 17, "settled_15_min_after_the_close": {"days": 1950, "corr": 0.9416222775681201, "gap_sd_pct": 1.1597721375794459}, "settled_at_the_close": {"days": 1531, "corr": 0.9961407533314635, "gap_sd_pct": 0.1799599912482349}} |
| PASS | L5 | `SVXY_volume` | {"rounded_away_until": null, "sessions_without_a_trade": {}} |
| PASS | L5 | `SVXY_split_days` | {"splits_compared": {"2014-01-24": 2.0, "2017-07-17": 2.0, "2018-09-18": 0.25, "2024-04-11": 2.0}, "splits_outside_the_comparison": 1, "worst_gap": 0.04413702745273951} |
| PASS | L5 | `SVXY_unexplained_days` | {"days": [], "count": 0} |
| WARN | L5 | `UVXY_tracks_index` | {"periods": [{"leverage": 2.0, "days": 1284, "corr": 0.9388607122156675, "slope": 1.8001964278342386}, {"leverage": 1.5, "days": 2197, "corr": 0.9839359108974196, "slope": 1.4487225867512532}], "days_left_out_index_move_over_20pct": 17, "settled_15_min_after_the_close": {"days": 1950, "corr": 0.9435989712574989, "gap_sd_pct": 2.4736067513082904}, "settled_at_the_close": {"days": 1531, "corr": 0.9979811583683448, "gap_sd_pct": 0.4077913639016207}} |
| WARN | L5 | `UVXY_volume` | {"rounded_away_until": "2015-05-19", "sessions_without_a_trade": {}} |
| PASS | L5 | `UVXY_split_days` | {"splits_compared": {"2013-06-10": 0.1, "2014-01-24": 0.25, "2015-05-20": 0.2, "2016-07-25": 0.2, "2017-01-12": 0.2, "2017-07-17": 0.25, "2018-09-18": 0.2, "2021-05-26": 0.1, "2023-06-23": 0.1, "2024-04-11": 0.2, "2025-11-20": 0.2}, "splits_outside_the_comparison": 2, "worst_gap": 0.09320274222972746} |
| WARN | L5 | `UVXY_unexplained_days` | {"days": ["2018-02-07", "2018-02-08"], "count": 2} |
| WARN | L5 | `VIXM_tracks_index` | {"periods": [{"leverage": 1.0, "days": 3497, "corr": 0.9453590097456341, "slope": 0.9394539485816208}], "days_left_out_index_move_over_20pct": 1, "settled_15_min_after_the_close": {"days": 1957, "corr": 0.928612575362806, "gap_sd_pct": 0.8003457285847596}, "settled_at_the_close": {"days": 1540, "corr": 0.973583174250898, "gap_sd_pct": 0.43682120936451496}} |
| PASS | L5 | `VIXM_volume` | {"rounded_away_until": null, "sessions_without_a_trade": {}} |
| PASS | L5 | `VIXM_split_days` | {"splits_compared": {"2014-11-06": 0.25, "2026-11-19": 0.5}, "splits_outside_the_comparison": 0, "worst_gap": 0.0021635194538602853} |
| PASS | L5 | `VIXM_unexplained_days` | {"days": [], "count": 0} |
| FAIL | L5 | `VXZ_tracks_index` | {"periods": [{"leverage": 1.0, "days": 2231, "corr": 0.8845928878836921, "slope": 0.895666091138114}], "days_left_out_index_move_over_20pct": 1, "settled_15_min_after_the_close": {"days": 691, "corr": 0.772063419629594, "gap_sd_pct": 1.759902493358667}, "settled_at_the_close": {"days": 1540, "corr": 0.9862179162861838, "gap_sd_pct": 0.30533418646561405}} |
| WARN | L5 | `VXZ_volume` | {"rounded_away_until": null, "sessions_without_a_trade": {"2018": 168, "2019": 1}} |
| PASS | L5 | `VXZ_split_days` | {"splits_compared": {"2024-07-24": 0.25}, "splits_outside_the_comparison": 0, "worst_gap": 0.0029610325409661353} |
| WARN | L5 | `VXZ_unexplained_days` | {"days": ["2018-02-14"], "count": 1} |

SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).
