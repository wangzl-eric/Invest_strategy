# Drawdown rule candidates on `up26_confirm_ts_bench2` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

Saved reviews: 84; judged long-only by the run: 84. Absolute limit -0.3. Self-check: the kill each run recorded, rebuilt from its saved series under its own reference and limit, differs in 0 of 84 reviews. Rows of the study that ended in an error (judged nowhere): 0.

`absolute_kill` = share of books below the absolute limit (the kill of rule set 1). `kill@x` = share killed when a kill also needs an excess drawdown beyond `x` against the reference. `leverage` = the same book held at that multiple of its weights.

## Kill rate by universe, reference and leverage
| universe   | reference               |   leverage |   n |   median_max_dd |   median_excess |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:-----------|:------------------------|-----------:|----:|----------------:|----------------:|----------------:|-------------:|------------:|-------------:|------------:|
| equity12   | benchmark               |      1.000 |  28 |          -0.393 |          -0.247 |           0.857 |        0.679 |       0.643 |        0.607 |       0.429 |
| equity12   | benchmark               |      1.250 |  28 |          -0.483 |          -0.317 |           1.000 |        0.964 |       0.821 |        0.786 |       0.786 |
| equity12   | benchmark               |      1.500 |  28 |          -0.560 |          -0.414 |           1.000 |        1.000 |       1.000 |        0.893 |       0.857 |
| equity12   | benchmark               |      2.000 |  28 |          -0.684 |          -0.643 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| theme104   | benchmark               |      1.000 |  28 |          -0.281 |          -0.026 |           0.393 |        0.143 |       0.071 |        0.036 |       0.036 |
| theme104   | benchmark               |      1.250 |  28 |          -0.342 |          -0.117 |           0.714 |        0.464 |       0.429 |        0.214 |       0.107 |
| theme104   | benchmark               |      1.500 |  28 |          -0.401 |          -0.190 |           0.857 |        0.821 |       0.821 |        0.607 |       0.393 |
| theme104   | benchmark               |      2.000 |  28 |          -0.511 |          -0.316 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| theme104   | sixty_forty (not built) |      1.000 |  28 |          -0.281 |          -0.245 |           0.393 |        0.357 |       0.357 |        0.250 |       0.214 |
| theme104   | sixty_forty (not built) |      1.250 |  28 |          -0.342 |          -0.226 |           0.714 |        0.714 |       0.679 |        0.643 |       0.500 |
| theme104   | sixty_forty (not built) |      1.500 |  28 |          -0.401 |          -0.320 |           0.857 |        0.857 |       0.857 |        0.857 |       0.821 |
| theme104   | sixty_forty (not built) |      2.000 |  28 |          -0.511 |          -0.433 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |
| track_a    | benchmark               |      1.000 |  28 |          -0.258 |          -0.215 |           0.143 |        0.143 |       0.143 |        0.143 |       0.071 |
| track_a    | benchmark               |      1.250 |  28 |          -0.321 |          -0.298 |           0.714 |        0.643 |       0.607 |        0.571 |       0.536 |
| track_a    | benchmark               |      1.500 |  28 |          -0.380 |          -0.383 |           0.929 |        0.857 |       0.857 |        0.857 |       0.821 |
| track_a    | benchmark               |      2.000 |  28 |          -0.488 |          -0.551 |           1.000 |        1.000 |       1.000 |        1.000 |       0.964 |
| track_a    | sixty_forty (not built) |      1.000 |  28 |          -0.258 |          -0.287 |           0.143 |        0.143 |       0.143 |        0.143 |       0.143 |
| track_a    | sixty_forty (not built) |      1.250 |  28 |          -0.321 |          -0.342 |           0.714 |        0.679 |       0.643 |        0.607 |       0.607 |
| track_a    | sixty_forty (not built) |      1.500 |  28 |          -0.380 |          -0.413 |           0.929 |        0.929 |       0.857 |        0.857 |       0.857 |
| track_a    | sixty_forty (not built) |      2.000 |  28 |          -0.488 |          -0.578 |           1.000 |        1.000 |       1.000 |        1.000 |       1.000 |

## Unlevered books by planted strength (`target_ic` 0 = no edge)
| scope       | reference               |   target_ic |   n |   absolute_kill |   kill@-0.05 |   kill@-0.1 |   kill@-0.15 |   kill@-0.2 |
|:------------|:------------------------|------------:|----:|----------------:|-------------:|------------:|-------------:|------------:|
| time_series | benchmark               |       0.000 |  36 |           0.611 |        0.472 |       0.444 |        0.417 |       0.306 |
| time_series | benchmark               |       0.020 |  12 |           0.417 |        0.250 |       0.167 |        0.167 |       0.083 |
| time_series | benchmark               |       0.030 |  12 |           0.333 |        0.167 |       0.167 |        0.167 |       0.083 |
| time_series | benchmark               |       0.050 |  12 |           0.333 |        0.167 |       0.167 |        0.167 |       0.083 |
| time_series | benchmark               |       0.080 |  12 |           0.333 |        0.250 |       0.167 |        0.083 |       0.083 |
| time_series | sixty_forty (not built) |       0.000 |  24 |           0.417 |        0.375 |       0.375 |        0.292 |       0.250 |
| time_series | sixty_forty (not built) |       0.020 |   8 |           0.250 |        0.250 |       0.250 |        0.125 |       0.125 |
| time_series | sixty_forty (not built) |       0.030 |   8 |           0.125 |        0.125 |       0.125 |        0.125 |       0.125 |
| time_series | sixty_forty (not built) |       0.050 |   8 |           0.125 |        0.125 |       0.125 |        0.125 |       0.125 |
| time_series | sixty_forty (not built) |       0.080 |   8 |           0.125 |        0.125 |       0.125 |        0.125 |       0.125 |

## Review verdict (PASS share) under each drawdown setting
Gates and other kills as each run recorded them; only the max-drawdown kill changes. `recorded` = the run's own verdict.
| scope       | reference               |   target_ic |   n |   recorded |   absolute rule |   pass@-0.05 |   pass@-0.1 |   pass@-0.15 |   pass@-0.2 |   no drawdown kill |
|:------------|:------------------------|------------:|----:|-----------:|----------------:|-------------:|------------:|-------------:|------------:|-------------------:|
| time_series | benchmark               |       0.000 |  36 |      0.000 |           0.000 |        0.000 |       0.000 |        0.000 |       0.000 |              0.000 |
| time_series | benchmark               |       0.020 |  12 |      0.000 |           0.000 |        0.000 |       0.000 |        0.000 |       0.000 |              0.000 |
| time_series | benchmark               |       0.030 |  12 |      0.000 |           0.000 |        0.000 |       0.000 |        0.000 |       0.000 |              0.000 |
| time_series | benchmark               |       0.050 |  12 |      0.167 |           0.167 |        0.167 |       0.167 |        0.167 |       0.167 |              0.167 |
| time_series | benchmark               |       0.080 |  12 |      0.583 |           0.417 |        0.500 |       0.583 |        0.583 |       0.583 |              0.583 |
| time_series | sixty_forty (not built) |       0.000 |  24 |      0.000 |           0.000 |        0.000 |       0.000 |        0.000 |       0.000 |              0.000 |
| time_series | sixty_forty (not built) |       0.020 |   8 |      0.000 |           0.000 |        0.000 |       0.000 |        0.000 |       0.000 |              0.000 |
| time_series | sixty_forty (not built) |       0.030 |   8 |      0.000 |           0.000 |        0.000 |       0.000 |        0.000 |       0.000 |              0.000 |
| time_series | sixty_forty (not built) |       0.050 |   8 |      0.125 |           0.125 |        0.125 |       0.125 |        0.125 |       0.125 |              0.125 |
| time_series | sixty_forty (not built) |       0.080 |   8 |      0.500 |           0.500 |        0.500 |       0.500 |        0.500 |       0.500 |              0.500 |
