# Drawdown rule candidates on `up26_confirm_ts_b10` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

Saved reviews: 779; judged long-only by the run: 779. Absolute limit -0.3. Self-check: the kill each run recorded, rebuilt from its saved series under its own reference and limit, differs in 0 of 779 reviews. Rows of the study that ended in an error (judged nowhere): 1.

`absolute_kill` = share of books below the absolute limit (the kill of rule set 1). `kill@x` = share killed when a kill also needs an excess drawdown beyond `x` against the reference. `leverage` = the same book held at that multiple of its weights.

## Kill rate by universe, reference and leverage
| universe   | reference               |   leverage |   n |   median_max_dd |   median_excess |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:-----------|:------------------------|-----------:|----:|----------------:|----------------:|----------------:|-------------:|------------:|-------------:|------------:|
| equity12   | benchmark               |      1.000 | 260 |          -0.406 |          -0.166 |           0.942 |        0.765 |       0.685 |        0.523 |       0.404 |
| equity12   | benchmark               |      1.250 | 260 |          -0.497 |          -0.277 |           0.996 |        0.981 |       0.904 |        0.831 |       0.731 |
| equity12   | benchmark               |      1.500 | 260 |          -0.587 |          -0.397 |           0.996 |        0.996 |       0.992 |        0.965 |       0.885 |
| equity12   | benchmark               |      2.000 | 260 |          -0.724 |          -0.601 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| equity12   | equal_weight_baseline   |      1.000 | 260 |          -0.406 |          -0.073 |           0.942 |        0.592 |       0.212 |        0.081 |       0.027 |
| equity12   | equal_weight_baseline   |      1.250 | 260 |          -0.497 |          -0.149 |           0.996 |        0.996 |       0.885 |        0.485 |       0.196 |
| equity12   | equal_weight_baseline   |      1.500 | 260 |          -0.587 |          -0.225 |           0.996 |        0.996 |       0.996 |        0.965 |       0.688 |
| equity12   | equal_weight_baseline   |      2.000 | 260 |          -0.724 |          -0.363 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| theme104   | benchmark               |      1.000 | 259 |          -0.288 |           0.036 |           0.421 |        0.124 |       0.081 |        0.066 |       0.039 |
| theme104   | benchmark               |      1.250 | 259 |          -0.358 |          -0.121 |           0.749 |        0.529 |       0.425 |        0.270 |       0.174 |
| theme104   | benchmark               |      1.500 | 259 |          -0.420 |          -0.203 |           0.938 |        0.838 |       0.737 |        0.641 |       0.494 |
| theme104   | benchmark               |      2.000 | 259 |          -0.534 |          -0.325 |           1.000 |        0.988 |       0.985 |        0.977 |       0.931 |
| theme104   | equal_weight_baseline   |      1.000 | 259 |          -0.288 |          -0.006 |           0.421 |        0.151 |       0.120 |        0.085 |       0.050 |
| theme104   | equal_weight_baseline   |      1.250 | 259 |          -0.358 |          -0.125 |           0.749 |        0.614 |       0.425 |        0.313 |       0.228 |
| theme104   | equal_weight_baseline   |      1.500 | 259 |          -0.420 |          -0.214 |           0.938 |        0.938 |       0.830 |        0.653 |       0.517 |
| theme104   | equal_weight_baseline   |      2.000 | 259 |          -0.534 |          -0.315 |           1.000 |        1.000 |       1.000 |        0.992 |       0.907 |
| theme104   | sixty_forty (not built) |      1.000 | 259 |          -0.288 |          -0.164 |           0.421 |        0.363 |       0.313 |        0.247 |       0.181 |
| theme104   | sixty_forty (not built) |      1.250 | 259 |          -0.358 |          -0.245 |           0.749 |        0.734 |       0.691 |        0.622 |       0.560 |
| theme104   | sixty_forty (not built) |      1.500 | 259 |          -0.420 |          -0.318 |           0.938 |        0.915 |       0.907 |        0.892 |       0.807 |
| theme104   | sixty_forty (not built) |      2.000 | 259 |          -0.534 |          -0.431 |           1.000 |        0.988 |       0.988 |        0.988 |       0.988 |
| track_a    | benchmark               |      1.000 | 260 |          -0.237 |          -0.085 |           0.123 |        0.065 |       0.062 |        0.058 |       0.042 |
| track_a    | benchmark               |      1.250 | 260 |          -0.293 |          -0.195 |           0.427 |        0.312 |       0.288 |        0.246 |       0.212 |
| track_a    | benchmark               |      1.500 | 260 |          -0.347 |          -0.250 |           0.769 |        0.658 |       0.635 |        0.562 |       0.469 |
| track_a    | benchmark               |      2.000 | 260 |          -0.444 |          -0.395 |           0.988 |        0.915 |       0.900 |        0.865 |       0.819 |
| track_a    | equal_weight_baseline   |      1.000 | 260 |          -0.237 |          -0.002 |           0.123 |        0.019 |       0.004 |        0.000 |       0.000 |
| track_a    | equal_weight_baseline   |      1.250 | 260 |          -0.293 |          -0.087 |           0.427 |        0.350 |       0.138 |        0.027 |       0.004 |
| track_a    | equal_weight_baseline   |      1.500 | 260 |          -0.347 |          -0.139 |           0.769 |        0.765 |       0.688 |        0.300 |       0.092 |
| track_a    | equal_weight_baseline   |      2.000 | 260 |          -0.444 |          -0.234 |           0.988 |        0.988 |       0.988 |        0.981 |       0.792 |
| track_a    | sixty_forty (not built) |      1.000 | 260 |          -0.237 |          -0.240 |           0.123 |        0.096 |       0.085 |        0.081 |       0.077 |
| track_a    | sixty_forty (not built) |      1.250 | 260 |          -0.293 |          -0.311 |           0.427 |        0.412 |       0.408 |        0.358 |       0.312 |
| track_a    | sixty_forty (not built) |      1.500 | 260 |          -0.347 |          -0.336 |           0.769 |        0.765 |       0.731 |        0.677 |       0.635 |
| track_a    | sixty_forty (not built) |      2.000 | 260 |          -0.444 |          -0.451 |           0.988 |        0.981 |       0.977 |        0.965 |       0.915 |

## Unlevered books by planted strength (`target_ic` 0 = no edge)
| scope       | reference               |   target_ic |   n |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:------------|:------------------------|------------:|----:|----------------:|-------------:|------------:|-------------:|------------:|
| time_series | benchmark               |       0.000 | 299 |           0.548 |        0.351 |       0.291 |        0.221 |       0.171 |
| time_series | benchmark               |       0.020 | 120 |           0.483 |        0.317 |       0.275 |        0.225 |       0.167 |
| time_series | benchmark               |       0.030 | 120 |           0.467 |        0.308 |       0.275 |        0.217 |       0.175 |
| time_series | benchmark               |       0.050 | 120 |           0.467 |        0.300 |       0.275 |        0.208 |       0.150 |
| time_series | benchmark               |       0.080 | 120 |           0.433 |        0.267 |       0.242 |        0.200 |       0.133 |
| time_series | equal_weight_baseline   |       0.000 | 299 |           0.548 |        0.304 |       0.140 |        0.074 |       0.033 |
| time_series | equal_weight_baseline   |       0.020 | 120 |           0.483 |        0.242 |       0.117 |        0.050 |       0.025 |
| time_series | equal_weight_baseline   |       0.030 | 120 |           0.467 |        0.233 |       0.117 |        0.050 |       0.025 |
| time_series | equal_weight_baseline   |       0.050 | 120 |           0.467 |        0.233 |       0.092 |        0.042 |       0.025 |
| time_series | equal_weight_baseline   |       0.080 | 120 |           0.433 |        0.183 |       0.050 |        0.033 |       0.008 |
| time_series | sixty_forty (not built) |       0.000 | 199 |           0.357 |        0.302 |       0.276 |        0.231 |       0.171 |
| time_series | sixty_forty (not built) |       0.020 |  80 |           0.250 |        0.212 |       0.175 |        0.175 |       0.125 |
| time_series | sixty_forty (not built) |       0.030 |  80 |           0.225 |        0.188 |       0.150 |        0.113 |       0.100 |
| time_series | sixty_forty (not built) |       0.050 |  80 |           0.225 |        0.188 |       0.150 |        0.113 |       0.100 |
| time_series | sixty_forty (not built) |       0.080 |  80 |           0.175 |        0.150 |       0.125 |        0.087 |       0.087 |

## Review verdict (PASS share) under each drawdown setting
Gates and other kills as each run recorded them; only the max-drawdown kill changes. `recorded` = the run's own verdict.
| scope       | reference               |   target_ic |   n |   recorded |   absolute rule |   pass@-0.05 |   pass@-0.1 |   pass@-0.15 |   pass@-0.2 |   no drawdown kill |
|:------------|:------------------------|------------:|----:|-----------:|----------------:|-------------:|------------:|-------------:|------------:|-------------------:|
| time_series | benchmark               |       0.000 | 299 |      0.033 |           0.017 |        0.027 |       0.030 |        0.030 |       0.033 |              0.033 |
| time_series | benchmark               |       0.020 | 120 |      0.117 |           0.058 |        0.092 |       0.092 |        0.092 |       0.100 |              0.117 |
| time_series | benchmark               |       0.030 | 120 |      0.175 |           0.100 |        0.150 |       0.150 |        0.150 |       0.150 |              0.175 |
| time_series | benchmark               |       0.050 | 120 |      0.283 |           0.175 |        0.233 |       0.233 |        0.250 |       0.258 |              0.283 |
| time_series | benchmark               |       0.080 | 120 |      0.458 |           0.300 |        0.383 |       0.392 |        0.408 |       0.433 |              0.467 |
| time_series | equal_weight_baseline   |       0.000 | 299 |      0.033 |           0.017 |        0.030 |       0.033 |        0.033 |       0.033 |              0.033 |
| time_series | equal_weight_baseline   |       0.020 | 120 |      0.117 |           0.058 |        0.108 |       0.117 |        0.117 |       0.117 |              0.117 |
| time_series | equal_weight_baseline   |       0.030 | 120 |      0.175 |           0.100 |        0.167 |       0.175 |        0.175 |       0.175 |              0.175 |
| time_series | equal_weight_baseline   |       0.050 | 120 |      0.283 |           0.175 |        0.267 |       0.283 |        0.283 |       0.283 |              0.283 |
| time_series | equal_weight_baseline   |       0.080 | 120 |      0.458 |           0.300 |        0.442 |       0.458 |        0.458 |       0.458 |              0.467 |
| time_series | sixty_forty (not built) |       0.000 | 199 |      0.045 |           0.025 |        0.025 |       0.030 |        0.035 |       0.045 |              0.045 |
| time_series | sixty_forty (not built) |       0.020 |  80 |      0.150 |           0.087 |        0.087 |       0.113 |        0.113 |       0.138 |              0.150 |
| time_series | sixty_forty (not built) |       0.030 |  80 |      0.225 |           0.138 |        0.138 |       0.175 |        0.200 |       0.212 |              0.225 |
| time_series | sixty_forty (not built) |       0.050 |  80 |      0.350 |           0.250 |        0.250 |       0.287 |        0.325 |       0.338 |              0.350 |
| time_series | sixty_forty (not built) |       0.080 |  80 |      0.525 |           0.438 |        0.450 |       0.463 |        0.500 |       0.500 |              0.537 |

## Screen and review of the same run, as recorded
| scope       |   target_ic |   n |   screen |   review |   both |
|:------------|------------:|----:|---------:|---------:|-------:|
| time_series |       0.000 | 299 |    0.030 |    0.033 |  0.000 |
| time_series |       0.020 | 120 |    0.450 |    0.117 |  0.092 |
| time_series |       0.030 | 120 |    0.708 |    0.175 |  0.167 |
| time_series |       0.050 | 120 |    0.942 |    0.283 |  0.275 |
| time_series |       0.080 | 120 |    0.992 |    0.458 |  0.458 |
