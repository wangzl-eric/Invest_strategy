# Screen rule candidates on `up26_confirm_xs` (SIMULATED)

SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never a trial, never in the signal ledger, the trial ledger, the pool or the research index.

`fp_` = share of null runs that pass (per universe, and pooled); `fp_b1_` the same for the long-biased null of a study run with `--score-bias 1`; `fp_max` the worst of them all. `pw_` = share of planted runs that pass at each planted IC, averaged over universes; `power_mean` = their mean over the zero-mean plants.

Saved screens: 1380. Self-check, recomputed against recorded: IC t 1.40e-07, non-overlapping t 9.03e-08 (largest absolute difference); time-series screens without a spanning alpha t: 0; rule-set-1 baseline verdicts that differ from the recorded one: 0. Recorded verdicts, each study judged here under the rules it ran with: 0 of 1380 differ.

## Runs per cell
|                                                         |   0.0 |   0.02 |   0.03 |   0.05 |   0.08 |
|:--------------------------------------------------------|------:|-------:|-------:|-------:|-------:|
| ('up26_confirm_xs', 0.0, 'equity12', 'cross_sectional') |   300 |     40 |     40 |     40 |     40 |
| ('up26_confirm_xs', 0.0, 'theme104', 'cross_sectional') |   300 |     40 |     40 |     40 |     40 |
| ('up26_confirm_xs', 0.0, 'track_a', 'cross_sectional')  |   300 |     40 |     40 |     40 |     40 |

## The IC t-test alone under the null, by lag rule
Share of null runs with p at or below each limit; a well-sized test sits at the limit.
|   score_bias | universe   | scope           | lag_rule               |   n |   median_lag |   p<=0.067 |   p<=0.05 |   p<=0.04 |   p<=0.03 |   p<=0.025 |   p<=0.02 |   p<=0.01 |
|-------------:|:-----------|:----------------|:-----------------------|----:|-------------:|-----------:|----------:|----------:|----------:|-----------:|----------:|----------:|
|        0.000 | equity12   | cross_sectional | lag_h                  | 300 |       21.000 |      0.097 |     0.067 |     0.063 |     0.047 |      0.040 |     0.037 |     0.027 |
|        0.000 | equity12   | cross_sectional | lag_2h                 | 300 |       42.000 |      0.067 |     0.060 |     0.047 |     0.037 |      0.037 |     0.027 |     0.023 |
|        0.000 | equity12   | cross_sectional | lag_3h                 | 300 |       63.000 |      0.067 |     0.057 |     0.040 |     0.037 |      0.033 |     0.027 |     0.020 |
|        0.000 | equity12   | cross_sectional | lag_4h                 | 300 |       84.000 |      0.067 |     0.057 |     0.040 |     0.037 |      0.027 |     0.027 |     0.020 |
|        0.000 | equity12   | cross_sectional | lag_6h                 | 300 |      126.000 |      0.067 |     0.057 |     0.043 |     0.033 |      0.027 |     0.023 |     0.020 |
|        0.000 | equity12   | cross_sectional | h_plus_score_half_life | 300 |       79.000 |      0.067 |     0.060 |     0.040 |     0.037 |      0.027 |     0.027 |     0.017 |
|        0.000 | equity12   | cross_sectional | andrews                | 300 |       73.000 |      0.067 |     0.057 |     0.040 |     0.037 |      0.030 |     0.027 |     0.020 |
|        0.000 | theme104   | cross_sectional | lag_h                  | 300 |       21.000 |      0.063 |     0.053 |     0.037 |     0.027 |      0.027 |     0.023 |     0.013 |
|        0.000 | theme104   | cross_sectional | lag_2h                 | 300 |       42.000 |      0.053 |     0.033 |     0.027 |     0.020 |      0.020 |     0.017 |     0.007 |
|        0.000 | theme104   | cross_sectional | lag_3h                 | 300 |       63.000 |      0.047 |     0.030 |     0.023 |     0.023 |      0.017 |     0.013 |     0.007 |
|        0.000 | theme104   | cross_sectional | lag_4h                 | 300 |       84.000 |      0.040 |     0.030 |     0.023 |     0.020 |      0.013 |     0.013 |     0.003 |
|        0.000 | theme104   | cross_sectional | lag_6h                 | 300 |      126.000 |      0.043 |     0.027 |     0.027 |     0.020 |      0.017 |     0.013 |     0.003 |
|        0.000 | theme104   | cross_sectional | h_plus_score_half_life | 300 |       84.000 |      0.043 |     0.030 |     0.023 |     0.020 |      0.013 |     0.013 |     0.003 |
|        0.000 | theme104   | cross_sectional | andrews                | 300 |       95.000 |      0.040 |     0.030 |     0.023 |     0.020 |      0.013 |     0.013 |     0.003 |
|        0.000 | track_a    | cross_sectional | lag_h                  | 300 |       21.000 |      0.147 |     0.133 |     0.113 |     0.083 |      0.073 |     0.063 |     0.027 |
|        0.000 | track_a    | cross_sectional | lag_2h                 | 300 |       42.000 |      0.127 |     0.097 |     0.077 |     0.063 |      0.043 |     0.033 |     0.020 |
|        0.000 | track_a    | cross_sectional | lag_3h                 | 300 |       63.000 |      0.120 |     0.087 |     0.073 |     0.050 |      0.040 |     0.030 |     0.017 |
|        0.000 | track_a    | cross_sectional | lag_4h                 | 300 |       84.000 |      0.117 |     0.087 |     0.067 |     0.050 |      0.037 |     0.027 |     0.017 |
|        0.000 | track_a    | cross_sectional | lag_6h                 | 300 |      126.000 |      0.117 |     0.080 |     0.063 |     0.050 |      0.030 |     0.027 |     0.017 |
|        0.000 | track_a    | cross_sectional | h_plus_score_half_life | 300 |       81.000 |      0.117 |     0.083 |     0.067 |     0.050 |      0.033 |     0.027 |     0.017 |
|        0.000 | track_a    | cross_sectional | andrews                | 300 |       80.000 |      0.117 |     0.087 |     0.067 |     0.050 |      0.037 |     0.027 |     0.017 |

## cross_sectional: rule set 1
| candidate                                                       |   fp_equity12 |   fp_theme104 |   fp_track_a |   fp_pooled |   fp_max |   fp_mean |   power_mean |   pw_0.02 |   pw_0.03 |   pw_0.05 |   pw_0.08 |
|:----------------------------------------------------------------|--------------:|--------------:|-------------:|------------:|---------:|----------:|-------------:|----------:|----------:|----------:|----------:|
| lag_h | p <= 0.067 | IC + spanning (set 1) | non-overlap t none |         0.040 |         0.013 |        0.060 |       0.038 |    0.060 |     0.038 |        0.640 |     0.258 |     0.550 |     0.808 |     0.942 |

## cross_sectional: candidates with false pass <= 0.05 in every universe and under every null, best mean power first
| candidate                                                                            |   fp_equity12 |   fp_theme104 |   fp_track_a |   fp_pooled |   fp_max |   fp_mean |   power_mean |   pw_0.02 |   pw_0.03 |   pw_0.05 |   pw_0.08 |
|:-------------------------------------------------------------------------------------|--------------:|--------------:|-------------:|------------:|---------:|----------:|-------------:|----------:|----------:|----------:|----------:|
| lag_2h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1                     |         0.020 |         0.010 |        0.047 |       0.026 |    0.047 |     0.026 |        0.637 |     0.250 |     0.550 |     0.808 |     0.942 |
| lag_3h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1                     |         0.020 |         0.010 |        0.047 |       0.026 |    0.047 |     0.026 |        0.635 |     0.250 |     0.542 |     0.808 |     0.942 |
| lag_4h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1                     |         0.020 |         0.010 |        0.047 |       0.026 |    0.047 |     0.026 |        0.635 |     0.250 |     0.542 |     0.808 |     0.942 |
| h_plus_score_half_life | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1     |         0.020 |         0.010 |        0.047 |       0.026 |    0.047 |     0.026 |        0.635 |     0.250 |     0.542 |     0.808 |     0.942 |
| andrews | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1                    |         0.020 |         0.010 |        0.047 |       0.026 |    0.047 |     0.026 |        0.635 |     0.250 |     0.542 |     0.808 |     0.942 |
| lag_6h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1                     |         0.020 |         0.010 |        0.047 |       0.026 |    0.047 |     0.026 |        0.633 |     0.242 |     0.542 |     0.808 |     0.942 |
| lag_2h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282                 |         0.010 |         0.007 |        0.043 |       0.020 |    0.043 |     0.020 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |
| lag_3h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282                 |         0.010 |         0.007 |        0.043 |       0.020 |    0.043 |     0.020 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |
| lag_4h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282                 |         0.010 |         0.007 |        0.043 |       0.020 |    0.043 |     0.020 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |
| h_plus_score_half_life | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282 |         0.010 |         0.007 |        0.043 |       0.020 |    0.043 |     0.020 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |
| andrews | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282                |         0.010 |         0.007 |        0.043 |       0.020 |    0.043 |     0.020 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |
| lag_h | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282                  |         0.010 |         0.007 |        0.050 |       0.022 |    0.050 |     0.022 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |

## cross_sectional: from rule set 1 to candidate set 2, one setting at a time
The last row is the candidate set: andrews | p <= 0.067 | IC + spanning (set 1) | non-overlap t >= 1.282.
| candidate                                      |   fp_equity12 |   fp_theme104 |   fp_track_a |   fp_pooled |   fp_max |   fp_mean |   power_mean |   pw_0.02 |   pw_0.03 |   pw_0.05 |   pw_0.08 |
|:-----------------------------------------------|--------------:|--------------:|-------------:|------------:|---------:|----------:|-------------:|----------:|----------:|----------:|----------:|
| rule set 1                                     |         0.040 |         0.013 |        0.060 |       0.038 |    0.060 |     0.038 |        0.640 |     0.258 |     0.550 |     0.808 |     0.942 |
| + Newey-West lag from the IC's own persistence |         0.030 |         0.010 |        0.053 |       0.031 |    0.053 |     0.031 |        0.637 |     0.258 |     0.542 |     0.808 |     0.942 |
| + non-overlapping t as a second gate           |         0.010 |         0.007 |        0.043 |       0.020 |    0.043 |     0.020 |        0.629 |     0.233 |     0.533 |     0.808 |     0.942 |
