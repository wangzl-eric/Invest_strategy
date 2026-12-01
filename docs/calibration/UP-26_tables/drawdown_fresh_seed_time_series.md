# Drawdown rule candidates on `up26_confirm_ts` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

Saved reviews: 779; judged long-only by the run: 779. Absolute limit -0.3. Self-check: the kill each run recorded, rebuilt from its saved series under its own reference and limit, differs in 0 of 779 reviews. Rows of the study that ended in an error (judged nowhere): 1.

`absolute_kill` = share of books below the absolute limit (the kill of rule set 1). `kill@x` = share killed when a kill also needs an excess drawdown beyond `x` against the reference. `leverage` = the same book held at that multiple of its weights.

## Kill rate by universe, reference and leverage
| universe   | reference               |   leverage |   n |   median_max_dd |   median_excess |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:-----------|:------------------------|-----------:|----:|----------------:|----------------:|----------------:|-------------:|------------:|-------------:|------------:|
| equity12   | benchmark               |      1.000 | 260 |          -0.400 |          -0.188 |           0.915 |        0.758 |       0.665 |        0.573 |       0.431 |
| equity12   | benchmark               |      1.250 | 260 |          -0.486 |          -0.292 |           0.996 |        0.981 |       0.912 |        0.850 |       0.731 |
| equity12   | benchmark               |      1.500 | 260 |          -0.565 |          -0.385 |           0.996 |        0.996 |       0.996 |        0.946 |       0.908 |
| equity12   | benchmark               |      2.000 | 260 |          -0.700 |          -0.592 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| equity12   | equal_weight_baseline   |      1.000 | 260 |          -0.400 |          -0.096 |           0.915 |        0.688 |       0.431 |        0.223 |       0.123 |
| equity12   | equal_weight_baseline   |      1.250 | 260 |          -0.486 |          -0.173 |           0.996 |        0.969 |       0.873 |        0.635 |       0.365 |
| equity12   | equal_weight_baseline   |      1.500 | 260 |          -0.565 |          -0.248 |           0.996 |        0.996 |       0.996 |        0.931 |       0.750 |
| equity12   | equal_weight_baseline   |      2.000 | 260 |          -0.700 |          -0.384 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| theme104   | benchmark               |      1.000 | 259 |          -0.288 |          -0.011 |           0.448 |        0.185 |       0.131 |        0.081 |       0.058 |
| theme104   | benchmark               |      1.250 | 259 |          -0.353 |          -0.103 |           0.764 |        0.521 |       0.390 |        0.278 |       0.193 |
| theme104   | benchmark               |      1.500 | 259 |          -0.414 |          -0.197 |           0.896 |        0.807 |       0.722 |        0.571 |       0.440 |
| theme104   | benchmark               |      2.000 | 259 |          -0.524 |          -0.321 |           1.000 |        0.988 |       0.985 |        0.981 |       0.950 |
| theme104   | equal_weight_baseline   |      1.000 | 259 |          -0.288 |          -0.032 |           0.448 |        0.181 |       0.131 |        0.112 |       0.085 |
| theme104   | equal_weight_baseline   |      1.250 | 259 |          -0.353 |          -0.110 |           0.764 |        0.672 |       0.409 |        0.293 |       0.228 |
| theme104   | equal_weight_baseline   |      1.500 | 259 |          -0.414 |          -0.224 |           0.896 |        0.884 |       0.826 |        0.649 |       0.510 |
| theme104   | equal_weight_baseline   |      2.000 | 259 |          -0.524 |          -0.320 |           1.000 |        1.000 |       0.996 |        0.988 |       0.888 |
| theme104   | sixty_forty (not built) |      1.000 | 259 |          -0.288 |          -0.187 |           0.448 |        0.382 |       0.363 |        0.286 |       0.205 |
| theme104   | sixty_forty (not built) |      1.250 | 259 |          -0.353 |          -0.233 |           0.764 |        0.737 |       0.710 |        0.633 |       0.498 |
| theme104   | sixty_forty (not built) |      1.500 | 259 |          -0.414 |          -0.307 |           0.896 |        0.888 |       0.884 |        0.853 |       0.768 |
| theme104   | sixty_forty (not built) |      2.000 | 259 |          -0.524 |          -0.421 |           1.000 |        0.996 |       0.996 |        0.992 |       0.988 |
| track_a    | benchmark               |      1.000 | 260 |          -0.245 |          -0.179 |           0.223 |        0.173 |       0.158 |        0.131 |       0.100 |
| track_a    | benchmark               |      1.250 | 260 |          -0.308 |          -0.270 |           0.538 |        0.450 |       0.419 |        0.381 |       0.335 |
| track_a    | benchmark               |      1.500 | 260 |          -0.363 |          -0.327 |           0.792 |        0.712 |       0.696 |        0.685 |       0.627 |
| track_a    | benchmark               |      2.000 | 260 |          -0.467 |          -0.463 |           0.996 |        0.973 |       0.954 |        0.935 |       0.919 |
| track_a    | equal_weight_baseline   |      1.000 | 260 |          -0.245 |          -0.112 |           0.223 |        0.204 |       0.131 |        0.058 |       0.023 |
| track_a    | equal_weight_baseline   |      1.250 | 260 |          -0.308 |          -0.163 |           0.538 |        0.519 |       0.450 |        0.315 |       0.146 |
| track_a    | equal_weight_baseline   |      1.500 | 260 |          -0.363 |          -0.219 |           0.792 |        0.788 |       0.754 |        0.642 |       0.465 |
| track_a    | equal_weight_baseline   |      2.000 | 260 |          -0.467 |          -0.311 |           0.996 |        0.996 |       0.996 |        0.996 |       0.942 |
| track_a    | sixty_forty (not built) |      1.000 | 260 |          -0.245 |          -0.258 |           0.223 |        0.219 |       0.212 |        0.200 |       0.173 |
| track_a    | sixty_forty (not built) |      1.250 | 260 |          -0.308 |          -0.319 |           0.538 |        0.512 |       0.504 |        0.465 |       0.435 |
| track_a    | sixty_forty (not built) |      1.500 | 260 |          -0.363 |          -0.382 |           0.792 |        0.773 |       0.758 |        0.723 |       0.708 |
| track_a    | sixty_forty (not built) |      2.000 | 260 |          -0.467 |          -0.485 |           0.996 |        0.996 |       0.992 |        0.981 |       0.973 |

## Unlevered books by planted strength (`target_ic` 0 = no edge)
| scope       | reference               |   target_ic |   n |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:------------|:------------------------|------------:|----:|----------------:|-------------:|------------:|-------------:|------------:|
| time_series | benchmark               |       0.000 | 299 |           0.649 |        0.465 |       0.398 |        0.331 |       0.258 |
| time_series | benchmark               |       0.020 | 120 |           0.517 |        0.400 |       0.342 |        0.275 |       0.208 |
| time_series | benchmark               |       0.030 | 120 |           0.475 |        0.342 |       0.292 |        0.233 |       0.158 |
| time_series | benchmark               |       0.050 | 120 |           0.450 |        0.292 |       0.242 |        0.208 |       0.150 |
| time_series | benchmark               |       0.080 | 120 |           0.375 |        0.225 |       0.200 |        0.158 |       0.117 |
| time_series | equal_weight_baseline   |       0.000 | 299 |           0.649 |        0.488 |       0.344 |        0.214 |       0.117 |
| time_series | equal_weight_baseline   |       0.020 | 120 |           0.517 |        0.358 |       0.225 |        0.108 |       0.075 |
| time_series | equal_weight_baseline   |       0.030 | 120 |           0.475 |        0.333 |       0.183 |        0.092 |       0.058 |
| time_series | equal_weight_baseline   |       0.050 | 120 |           0.450 |        0.233 |       0.150 |        0.067 |       0.042 |
| time_series | equal_weight_baseline   |       0.080 | 120 |           0.375 |        0.183 |       0.083 |        0.050 |       0.033 |
| time_series | sixty_forty (not built) |       0.000 | 199 |           0.497 |        0.447 |       0.427 |        0.367 |       0.291 |
| time_series | sixty_forty (not built) |       0.020 |  80 |           0.312 |        0.287 |       0.287 |        0.250 |       0.175 |
| time_series | sixty_forty (not built) |       0.030 |  80 |           0.250 |        0.225 |       0.212 |        0.188 |       0.150 |
| time_series | sixty_forty (not built) |       0.050 |  80 |           0.212 |        0.188 |       0.175 |        0.138 |       0.113 |
| time_series | sixty_forty (not built) |       0.080 |  80 |           0.163 |        0.138 |       0.125 |        0.087 |       0.062 |

## Review verdict (PASS share) under each drawdown setting
Gates and other kills as each run recorded them; only the max-drawdown kill changes. `recorded` = the run's own verdict.
| scope       | reference               |   target_ic |   n |   recorded |   absolute rule |   pass@-0.05 |   pass@-0.1 |   pass@-0.15 |   pass@-0.2 |   no drawdown kill |
|:------------|:------------------------|------------:|----:|-----------:|----------------:|-------------:|------------:|-------------:|------------:|-------------------:|
| time_series | benchmark               |       0.000 | 299 |      0.020 |           0.007 |        0.017 |       0.020 |        0.020 |       0.020 |              0.020 |
| time_series | benchmark               |       0.020 | 120 |      0.150 |           0.083 |        0.133 |       0.142 |        0.142 |       0.142 |              0.150 |
| time_series | benchmark               |       0.030 | 120 |      0.225 |           0.142 |        0.208 |       0.208 |        0.217 |       0.233 |              0.233 |
| time_series | benchmark               |       0.050 | 120 |      0.450 |           0.300 |        0.375 |       0.400 |        0.417 |       0.442 |              0.483 |
| time_series | benchmark               |       0.080 | 120 |      0.658 |           0.467 |        0.567 |       0.592 |        0.625 |       0.650 |              0.717 |
| time_series | equal_weight_baseline   |       0.000 | 299 |      0.020 |           0.007 |        0.020 |       0.020 |        0.020 |       0.020 |              0.020 |
| time_series | equal_weight_baseline   |       0.020 | 120 |      0.150 |           0.083 |        0.133 |       0.150 |        0.150 |       0.150 |              0.150 |
| time_series | equal_weight_baseline   |       0.030 | 120 |      0.225 |           0.142 |        0.192 |       0.225 |        0.233 |       0.233 |              0.233 |
| time_series | equal_weight_baseline   |       0.050 | 120 |      0.450 |           0.300 |        0.433 |       0.450 |        0.467 |       0.475 |              0.483 |
| time_series | equal_weight_baseline   |       0.080 | 120 |      0.658 |           0.467 |        0.608 |       0.658 |        0.683 |       0.692 |              0.717 |
| time_series | sixty_forty (not built) |       0.000 | 199 |      0.025 |           0.010 |        0.020 |       0.020 |        0.020 |       0.025 |              0.025 |
| time_series | sixty_forty (not built) |       0.020 |  80 |      0.200 |           0.125 |        0.138 |       0.138 |        0.163 |       0.200 |              0.200 |
| time_series | sixty_forty (not built) |       0.030 |  80 |      0.287 |           0.200 |        0.212 |       0.225 |        0.250 |       0.275 |              0.287 |
| time_series | sixty_forty (not built) |       0.050 |  80 |      0.512 |           0.412 |        0.438 |       0.450 |        0.487 |       0.512 |              0.525 |
| time_series | sixty_forty (not built) |       0.080 |  80 |      0.700 |           0.600 |        0.625 |       0.637 |        0.675 |       0.700 |              0.713 |

## Screen and review of the same run, as recorded
| scope       |   target_ic |   n |   screen |   review |   both |
|:------------|------------:|----:|---------:|---------:|-------:|
| time_series |       0.000 | 299 |    0.030 |    0.020 |  0.000 |
| time_series |       0.020 | 120 |    0.325 |    0.150 |  0.108 |
| time_series |       0.030 | 120 |    0.575 |    0.225 |  0.192 |
| time_series |       0.050 | 120 |    0.875 |    0.450 |  0.450 |
| time_series |       0.080 | 120 |    1.000 |    0.658 |  0.658 |
