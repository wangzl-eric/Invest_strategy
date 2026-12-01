# What keeps long-biased noise out: each baseline or the joint alpha on `up26_confirm_ts`, `up26_confirm_ts_b10`, `up26_confirm_ts_b20` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

Time-series screens read: 4140.

`each` = each baseline's spanning alpha t > 1.0 (Andrews lag, p <= 0.067, no non-overlap gate); `each_without_inverse_vol` = the same rule read on the equal-weight and momentum baselines only; `joint` = the proposed rule.

### No-edge runs: share with the alpha t above the bar, by score bias

|   score_bias |   alpha_t>1 vs equal_weight |   alpha_t>1 vs inverse_vol |   alpha_t>1 vs momentum_12_1 |   joint_alpha_t>1.645 |
|-------------:|----------------------------:|---------------------------:|-----------------------------:|----------------------:|
|        0.000 |                       0.103 |                      0.109 |                        0.109 |                 0.028 |
|        1.000 |                       0.096 |                      0.029 |                        0.851 |                 0.027 |
|        2.000 |                       0.083 |                      0.011 |                        0.884 |                 0.018 |

### No-edge runs: median alpha t, by score bias

|   score_bias |   t_equal_weight |   t_inverse_vol |   t_momentum_12_1 |   joint_span_t |
|-------------:|-----------------:|----------------:|------------------:|---------------:|
|         0.00 |            -0.32 |           -0.30 |             -0.28 |          -0.34 |
|         1.00 |            -0.37 |           -1.23 |              2.06 |          -0.37 |
|         2.00 |            -0.40 |           -1.48 |              2.17 |          -0.42 |

### No-edge runs: share that pass the screen (false pass)

|                   |   each |   each_without_inverse_vol |   joint |
|:------------------|-------:|---------------------------:|--------:|
| (0.0, 'equity12') |  0.050 |                      0.050 |   0.033 |
| (0.0, 'theme104') |  0.033 |                      0.040 |   0.010 |
| (0.0, 'track_a')  |  0.043 |                      0.047 |   0.010 |
| (1.0, 'equity12') |  0.053 |                      0.113 |   0.047 |
| (1.0, 'theme104') |  0.000 |                      0.060 |   0.013 |
| (1.0, 'track_a')  |  0.023 |                      0.103 |   0.017 |
| (2.0, 'equity12') |  0.023 |                      0.093 |   0.023 |
| (2.0, 'theme104') |  0.000 |                      0.050 |   0.007 |
| (2.0, 'track_a')  |  0.000 |                      0.090 |   0.020 |

### Planted runs: share that pass the screen (power)

|             |   each |   each_without_inverse_vol |   joint |
|:------------|-------:|---------------------------:|--------:|
| (0.0, 0.02) |  0.433 |                      0.433 |   0.325 |
| (0.0, 0.03) |  0.700 |                      0.742 |   0.575 |
| (0.0, 0.05) |  0.958 |                      0.958 |   0.875 |
| (0.0, 0.08) |  1.000 |                      1.000 |   1.000 |
| (1.0, 0.02) |  0.167 |                      0.675 |   0.450 |
| (1.0, 0.03) |  0.375 |                      0.833 |   0.708 |
| (1.0, 0.05) |  0.750 |                      0.983 |   0.942 |
| (1.0, 0.08) |  0.983 |                      0.992 |   0.992 |
| (2.0, 0.02) |  0.058 |                      0.650 |   0.467 |
| (2.0, 0.03) |  0.133 |                      0.817 |   0.725 |
| (2.0, 0.05) |  0.367 |                      0.967 |   0.958 |
| (2.0, 0.08) |  0.650 |                      0.983 |   0.983 |

### The baseline books themselves: annualised Sharpe on each simulated path

| universe   |   paths |   median_sharpe_equal_weight |   median_sharpe_inverse_vol |   share_inverse_vol_higher |
|:-----------|--------:|-----------------------------:|----------------------------:|---------------------------:|
| equity12   | 300.000 |                        0.483 |                       0.524 |                      0.887 |
| theme104   | 300.000 |                        0.609 |                       0.804 |                      0.990 |
| track_a    | 300.000 |                        0.500 |                       0.716 |                      0.990 |
