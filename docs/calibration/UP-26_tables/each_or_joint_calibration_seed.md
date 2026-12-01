# What keeps long-biased noise out: each baseline or the joint alpha on `up26_cal`, `up26_cal_b10`, `up26_cal_b20` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

Time-series screens read: 4140.

`each` = each baseline's spanning alpha t > 1.0 (Andrews lag, p <= 0.067, no non-overlap gate); `each_without_inverse_vol` = the same rule read on the equal-weight and momentum baselines only; `joint` = the proposed rule.

### No-edge runs: share with the alpha t above the bar, by score bias

|   score_bias |   alpha_t>1 vs equal_weight |   alpha_t>1 vs inverse_vol |   alpha_t>1 vs momentum_12_1 |   joint_alpha_t>1.645 |
|-------------:|----------------------------:|---------------------------:|-----------------------------:|----------------------:|
|        0.000 |                       0.094 |                      0.090 |                        0.091 |                 0.028 |
|        1.000 |                       0.090 |                      0.024 |                        0.861 |                 0.022 |
|        2.000 |                       0.086 |                      0.013 |                        0.900 |                 0.017 |

### No-edge runs: median alpha t, by score bias

|   score_bias |   t_equal_weight |   t_inverse_vol |   t_momentum_12_1 |   joint_span_t |
|-------------:|-----------------:|----------------:|------------------:|---------------:|
|         0.00 |            -0.32 |           -0.28 |             -0.34 |          -0.28 |
|         1.00 |            -0.35 |           -1.21 |              2.01 |          -0.30 |
|         2.00 |            -0.38 |           -1.39 |              2.15 |          -0.35 |

### No-edge runs: share that pass the screen (false pass)

|                   |   each |   each_without_inverse_vol |   joint |
|:------------------|-------:|---------------------------:|--------:|
| (0.0, 'equity12') |  0.050 |                      0.053 |   0.020 |
| (0.0, 'theme104') |  0.023 |                      0.023 |   0.010 |
| (0.0, 'track_a')  |  0.023 |                      0.023 |   0.017 |
| (1.0, 'equity12') |  0.037 |                      0.110 |   0.033 |
| (1.0, 'theme104') |  0.003 |                      0.063 |   0.020 |
| (1.0, 'track_a')  |  0.010 |                      0.077 |   0.010 |
| (2.0, 'equity12') |  0.007 |                      0.097 |   0.013 |
| (2.0, 'theme104') |  0.003 |                      0.060 |   0.020 |
| (2.0, 'track_a')  |  0.003 |                      0.080 |   0.013 |

### Planted runs: share that pass the screen (power)

|             |   each |   each_without_inverse_vol |   joint |
|:------------|-------:|---------------------------:|--------:|
| (0.0, 0.02) |  0.492 |                      0.492 |   0.375 |
| (0.0, 0.03) |  0.642 |                      0.642 |   0.575 |
| (0.0, 0.05) |  0.875 |                      0.875 |   0.833 |
| (0.0, 0.08) |  0.967 |                      0.967 |   0.967 |
| (1.0, 0.02) |  0.167 |                      0.683 |   0.517 |
| (1.0, 0.03) |  0.342 |                      0.833 |   0.692 |
| (1.0, 0.05) |  0.667 |                      0.967 |   0.925 |
| (1.0, 0.08) |  0.975 |                      1.000 |   1.000 |
| (2.0, 0.02) |  0.050 |                      0.667 |   0.517 |
| (2.0, 0.03) |  0.142 |                      0.817 |   0.767 |
| (2.0, 0.05) |  0.292 |                      0.950 |   0.933 |
| (2.0, 0.08) |  0.567 |                      0.983 |   0.983 |

### The baseline books themselves: annualised Sharpe on each simulated path

| universe   |   paths |   median_sharpe_equal_weight |   median_sharpe_inverse_vol |   share_inverse_vol_higher |
|:-----------|--------:|-----------------------------:|----------------------------:|---------------------------:|
| equity12   | 300.000 |                        0.469 |                       0.523 |                      0.913 |
| theme104   | 300.000 |                        0.616 |                       0.797 |                      0.977 |
| track_a    | 300.000 |                        0.465 |                       0.693 |                      0.967 |
