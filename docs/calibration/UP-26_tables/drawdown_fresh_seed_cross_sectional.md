# Drawdown rule candidates on `up26_confirm_xs` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

Saved reviews: 779; judged long-only by the run: 779. Absolute limit -0.3. Self-check: the kill each run recorded, rebuilt from its saved series under its own reference and limit, differs in 0 of 779 reviews. Rows of the study that ended in an error (judged nowhere): 1.

`absolute_kill` = share of books below the absolute limit (the kill of rule set 1). `kill@x` = share killed when a kill also needs an excess drawdown beyond `x` against the reference. `leverage` = the same book held at that multiple of its weights.

## Kill rate by universe, reference and leverage
| universe   | reference               |   leverage |   n |   median_max_dd |   median_excess |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:-----------|:------------------------|-----------:|----:|----------------:|----------------:|----------------:|-------------:|------------:|-------------:|------------:|
| equity12   | benchmark               |      1.000 | 260 |          -0.418 |          -0.224 |           0.931 |        0.873 |       0.812 |        0.692 |       0.542 |
| equity12   | benchmark               |      1.250 | 260 |          -0.507 |          -0.340 |           0.996 |        0.969 |       0.965 |        0.931 |       0.873 |
| equity12   | benchmark               |      1.500 | 260 |          -0.589 |          -0.448 |           1.000 |        1.000 |       1.000 |        0.981 |       0.969 |
| equity12   | benchmark               |      2.000 | 260 |          -0.729 |          -0.698 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| equity12   | equal_weight_baseline   |      1.000 | 260 |          -0.418 |          -0.137 |           0.931 |        0.812 |       0.600 |        0.392 |       0.181 |
| equity12   | equal_weight_baseline   |      1.250 | 260 |          -0.507 |          -0.222 |           0.996 |        0.996 |       0.981 |        0.808 |       0.588 |
| equity12   | equal_weight_baseline   |      1.500 | 260 |          -0.589 |          -0.306 |           1.000 |        1.000 |       1.000 |        0.992 |       0.873 |
| equity12   | equal_weight_baseline   |      2.000 | 260 |          -0.729 |          -0.459 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| theme104   | benchmark               |      1.000 | 259 |          -0.298 |          -0.060 |           0.483 |        0.247 |       0.178 |        0.124 |       0.093 |
| theme104   | benchmark               |      1.250 | 259 |          -0.366 |          -0.147 |           0.822 |        0.618 |       0.517 |        0.402 |       0.297 |
| theme104   | benchmark               |      1.500 | 259 |          -0.433 |          -0.233 |           0.946 |        0.861 |       0.784 |        0.683 |       0.564 |
| theme104   | benchmark               |      2.000 | 259 |          -0.549 |          -0.353 |           1.000 |        0.996 |       0.996 |        0.992 |       0.973 |
| theme104   | equal_weight_baseline   |      1.000 | 259 |          -0.298 |          -0.075 |           0.483 |        0.301 |       0.178 |        0.143 |       0.131 |
| theme104   | equal_weight_baseline   |      1.250 | 259 |          -0.366 |          -0.145 |           0.822 |        0.761 |       0.606 |        0.398 |       0.301 |
| theme104   | equal_weight_baseline   |      1.500 | 259 |          -0.433 |          -0.241 |           0.946 |        0.934 |       0.896 |        0.788 |       0.633 |
| theme104   | equal_weight_baseline   |      2.000 | 259 |          -0.549 |          -0.342 |           1.000 |        1.000 |       1.000 |        0.988 |       0.942 |
| theme104   | sixty_forty (not built) |      1.000 | 259 |          -0.298 |          -0.210 |           0.483 |        0.440 |       0.405 |        0.359 |       0.243 |
| theme104   | sixty_forty (not built) |      1.250 | 259 |          -0.366 |          -0.271 |           0.822 |        0.799 |       0.776 |        0.695 |       0.622 |
| theme104   | sixty_forty (not built) |      1.500 | 259 |          -0.433 |          -0.332 |           0.946 |        0.931 |       0.919 |        0.896 |       0.834 |
| theme104   | sixty_forty (not built) |      2.000 | 259 |          -0.549 |          -0.442 |           1.000 |        1.000 |       0.996 |        0.996 |       0.996 |
| track_a    | benchmark               |      1.000 | 260 |          -0.277 |          -0.248 |           0.365 |        0.277 |       0.262 |        0.242 |       0.215 |
| track_a    | benchmark               |      1.250 | 260 |          -0.343 |          -0.352 |           0.685 |        0.604 |       0.588 |        0.542 |       0.481 |
| track_a    | benchmark               |      1.500 | 260 |          -0.404 |          -0.438 |           0.865 |        0.812 |       0.792 |        0.765 |       0.742 |
| track_a    | benchmark               |      2.000 | 260 |          -0.510 |          -0.642 |           0.996 |        0.985 |       0.969 |        0.965 |       0.950 |
| track_a    | equal_weight_baseline   |      1.000 | 260 |          -0.277 |          -0.171 |           0.365 |        0.350 |       0.312 |        0.204 |       0.115 |
| track_a    | equal_weight_baseline   |      1.250 | 260 |          -0.343 |          -0.221 |           0.685 |        0.681 |       0.642 |        0.554 |       0.419 |
| track_a    | equal_weight_baseline   |      1.500 | 260 |          -0.404 |          -0.279 |           0.865 |        0.865 |       0.858 |        0.835 |       0.715 |
| track_a    | equal_weight_baseline   |      2.000 | 260 |          -0.510 |          -0.382 |           0.996 |        0.996 |       0.992 |        0.992 |       0.981 |
| track_a    | sixty_forty (not built) |      1.000 | 260 |          -0.277 |          -0.338 |           0.365 |        0.346 |       0.319 |        0.300 |       0.288 |
| track_a    | sixty_forty (not built) |      1.250 | 260 |          -0.343 |          -0.377 |           0.685 |        0.681 |       0.650 |        0.623 |       0.600 |
| track_a    | sixty_forty (not built) |      1.500 | 260 |          -0.404 |          -0.439 |           0.865 |        0.862 |       0.846 |        0.823 |       0.804 |
| track_a    | sixty_forty (not built) |      2.000 | 260 |          -0.510 |          -0.586 |           0.996 |        0.996 |       0.996 |        0.996 |       0.985 |

## Unlevered books by planted strength (`target_ic` 0 = no edge)
| scope           | reference               |   target_ic |   n |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:----------------|:------------------------|------------:|----:|----------------:|-------------:|------------:|-------------:|------------:|
| cross_sectional | benchmark               |       0.000 | 299 |           0.702 |        0.535 |       0.495 |        0.445 |       0.355 |
| cross_sectional | benchmark               |       0.020 | 120 |           0.583 |        0.458 |       0.433 |        0.358 |       0.300 |
| cross_sectional | benchmark               |       0.030 | 120 |           0.550 |        0.442 |       0.408 |        0.325 |       0.258 |
| cross_sectional | benchmark               |       0.050 | 120 |           0.508 |        0.425 |       0.367 |        0.300 |       0.233 |
| cross_sectional | benchmark               |       0.080 | 120 |           0.458 |        0.367 |       0.267 |        0.200 |       0.167 |
| cross_sectional | equal_weight_baseline   |       0.000 | 299 |           0.702 |        0.605 |       0.488 |        0.341 |       0.221 |
| cross_sectional | equal_weight_baseline   |       0.020 | 120 |           0.583 |        0.483 |       0.342 |        0.275 |       0.150 |
| cross_sectional | equal_weight_baseline   |       0.030 | 120 |           0.550 |        0.458 |       0.333 |        0.233 |       0.108 |
| cross_sectional | equal_weight_baseline   |       0.050 | 120 |           0.508 |        0.417 |       0.267 |        0.142 |       0.075 |
| cross_sectional | equal_weight_baseline   |       0.080 | 120 |           0.458 |        0.300 |       0.200 |        0.100 |       0.042 |
| cross_sectional | sixty_forty (not built) |       0.000 | 199 |           0.583 |        0.543 |       0.513 |        0.467 |       0.407 |
| cross_sectional | sixty_forty (not built) |       0.020 |  80 |           0.412 |        0.388 |       0.350 |        0.312 |       0.237 |
| cross_sectional | sixty_forty (not built) |       0.030 |  80 |           0.362 |        0.338 |       0.312 |        0.287 |       0.200 |
| cross_sectional | sixty_forty (not built) |       0.050 |  80 |           0.300 |        0.275 |       0.237 |        0.225 |       0.163 |
| cross_sectional | sixty_forty (not built) |       0.080 |  80 |           0.225 |        0.200 |       0.175 |        0.150 |       0.113 |

## Review verdict (PASS share) under each drawdown setting
Gates and other kills as each run recorded them; only the max-drawdown kill changes. `recorded` = the run's own verdict.
| scope           | reference               |   target_ic |   n |   recorded |   absolute rule |   pass@-0.05 |   pass@-0.1 |   pass@-0.15 |   pass@-0.2 |   no drawdown kill |
|:----------------|:------------------------|------------:|----:|-----------:|----------------:|-------------:|------------:|-------------:|------------:|-------------------:|
| cross_sectional | benchmark               |       0.000 | 299 |      0.013 |           0.003 |        0.013 |       0.013 |        0.013 |       0.013 |              0.017 |
| cross_sectional | benchmark               |       0.020 | 120 |      0.142 |           0.083 |        0.108 |       0.125 |        0.133 |       0.133 |              0.142 |
| cross_sectional | benchmark               |       0.030 | 120 |      0.200 |           0.142 |        0.175 |       0.192 |        0.208 |       0.208 |              0.208 |
| cross_sectional | benchmark               |       0.050 | 120 |      0.392 |           0.275 |        0.325 |       0.367 |        0.375 |       0.392 |              0.417 |
| cross_sectional | benchmark               |       0.080 | 120 |      0.542 |           0.375 |        0.433 |       0.500 |        0.550 |       0.558 |              0.583 |
| cross_sectional | equal_weight_baseline   |       0.000 | 299 |      0.013 |           0.003 |        0.013 |       0.013 |        0.017 |       0.017 |              0.017 |
| cross_sectional | equal_weight_baseline   |       0.020 | 120 |      0.142 |           0.083 |        0.108 |       0.142 |        0.142 |       0.142 |              0.142 |
| cross_sectional | equal_weight_baseline   |       0.030 | 120 |      0.200 |           0.142 |        0.175 |       0.200 |        0.200 |       0.200 |              0.208 |
| cross_sectional | equal_weight_baseline   |       0.050 | 120 |      0.392 |           0.275 |        0.333 |       0.392 |        0.392 |       0.400 |              0.417 |
| cross_sectional | equal_weight_baseline   |       0.080 | 120 |      0.542 |           0.375 |        0.492 |       0.542 |        0.558 |       0.567 |              0.583 |
| cross_sectional | sixty_forty (not built) |       0.000 | 199 |      0.020 |           0.005 |        0.005 |       0.005 |        0.020 |       0.020 |              0.025 |
| cross_sectional | sixty_forty (not built) |       0.020 |  80 |      0.200 |           0.125 |        0.138 |       0.138 |        0.150 |       0.163 |              0.200 |
| cross_sectional | sixty_forty (not built) |       0.030 |  80 |      0.275 |           0.200 |        0.212 |       0.225 |        0.237 |       0.275 |              0.287 |
| cross_sectional | sixty_forty (not built) |       0.050 |  80 |      0.487 |           0.400 |        0.412 |       0.450 |        0.450 |       0.500 |              0.525 |
| cross_sectional | sixty_forty (not built) |       0.080 |  80 |      0.662 |           0.550 |        0.575 |       0.600 |        0.625 |       0.662 |              0.713 |

## Screen and review of the same run, as recorded
| scope           |   target_ic |   n |   screen |   review |   both |
|:----------------|------------:|----:|---------:|---------:|-------:|
| cross_sectional |       0.000 | 299 |    0.020 |    0.013 |  0.000 |
| cross_sectional |       0.020 | 120 |    0.233 |    0.142 |  0.058 |
| cross_sectional |       0.030 | 120 |    0.533 |    0.200 |  0.117 |
| cross_sectional |       0.050 | 120 |    0.808 |    0.392 |  0.342 |
| cross_sectional |       0.080 | 120 |    0.942 |    0.542 |  0.542 |
