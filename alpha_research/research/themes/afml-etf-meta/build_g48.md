# G48 plan: the AFML pipeline as a shared, tested module

<!-- 2026-12-07: written by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67). Committed and pushed before the reproduction run. -->
<!-- 2026-12-07: amended before any run (equivalence step, null draws, read 2 a reader's check); run log and result filled after the runs. -->

Goal G48, kind build (non-trial), DX67: "地基和市场无关" (the foundation does not depend on the market). The G49 pipeline (`knowledge/studies/2026-12-04_afml_walkthrough/walk.py`) and G46's harness (`triage_g46.py`) become one shared, tested package. Single stocks (DX65) and later markets can then use it. No real forward return is paired with a score, and nothing here is a trial.

## 1. Path and pieces

Package `alpha_research/backtests/afml/`. One file per piece:

| File | Piece | AFML | Comes from |
|---|---|---|---|
| `bars.py` | `ewma_vol`: past-only EWMA volatility of daily log returns (span 100, 60 observations first) | 3.1 | `walk.daily_vol` |
| `bars.py` | `cusum_events`: symmetric CUSUM filter, threshold `mult` × the day-before volatility | 2.5.2.1 | `walk.cusum_events` |
| `bars.py` | `dollar_bars`: a bar closes when dollar value summed since the last bar reaches a threshold. The threshold is either fixed, or `mult` × the trailing mean over `window` input bars, so daily, intraday or single-stock inputs pass in the same way | 2.3.1 | `triage_g46.dollar_bar_closes` (generalised) |
| `labels.py` | `SideBarrierLabeler` subclasses `labeling.py`'s `TripleBarrierLabeler` (extended, not copied; review F5). It adds an external past-only volatility, a barrier unit (`daily` = σ_t, or `horizon` = σ_t √H) and a side. `side_labels` returns t1, held, barrier, ret, meta and censored for long and short events. A short runs the long labeler with the two multipliers swapped, so asymmetric barriers stay correct | 3.1-3.6 | `walk.HorizonVolLabeler`, `walk.side_labels` |
| `weights.py` | `concurrency`, `average_uniqueness` (spans (p0, p1] per ETF, prefix sums), `sequential_bootstrap` and `bootstrap_probabilities` | 4.2-4.5 | `triage_g46.uniqueness_fast` (= `walk.uniqueness`); the bootstrap is new. The 1/H × 1/N_t weight in `knowledge/studies/2026-12-03_eda_etf_daily_timing/pipeline.py` is the fixed-horizon special case, and a test checks the general code gives 1/H there |
| `cv.py` | `purged_date_folds`: `purged_kfold_split` (used unchanged) on whole dates for a pooled panel, with an embargo in sessions. Also `year_start`, `first_oos_year` and `yearly_walk_forward` (expanding yearly refits, labels ended before the year start less the embargo, uniqueness weights) | 7.4, 12 | `walk.purged_folds`, `walk.year_start`, `walk.first_oos_year`, `triage_g46.walk_forward` |
| `model.py` | `MetaModel`: logistic regression and HGB at G49's fixed settings | 3.6 | `walk.MetaModel` |
| `fracdiff.py` | `ffd_weights`, `ffd`: fixed-width-window fractional differencing | 5.5 | `walk.ffd_weights`, `walk.ffd` |
| `sizing.py` | `bet_size` (2N(z) − 1, floored at 0), `quantile_keep` (whole-window cutoff per group), `past_quantile_keep` (past-only cutoff with warm-up) | 10.3 | `walk.bet_size`, `triage_g46.quantile_keep`, `triage_g46.past_keep` |
| `nulls.py` | `SideRotation`: the side-matched rotation null of rule 2, with each group's keep count asserted. Also `shuffle_within` | — | `triage_g46.Rotation`, `walk.shuffle_within` |
| `power.py` | `wilson`, `above_nominal`, `centred_power` (bar = mean + z* × sd of the strength-0 Z; power per step with Wilson and normal approximation), `probit_min_effect` | — | `triage_g46.wilson`, `above_nominal`, `centred`, `probit_min_effect` |

Rules held:

- **Additive.** No existing module is edited. `labeling.py` is subclassed and `cross_validation.py` is called unchanged. The study files (`walk.py`, `triage_g46.py`) stay as they are, because they are the record of G49 and G46.
- **Known-answer unit tests** in `tests/unit/test_afml_pipeline.py`, one or more per piece:
  - hand-checked small series;
  - a first-touch case for each barrier (upper, lower, vertical), long and short, plus asymmetric multipliers and both units;
  - AFML's three-label sequential-bootstrap example (draw probabilities 5/14, 3/14, 6/14 after the middle label is drawn);
  - the past-only cutoff against a brute-force version;
  - a keep share unchanged under every rotation;
  - Wilson's interval at 3/40.
- **HGB version pin.** HGB results move across scikit-learn versions (G49: 1.7.2 against 1.9.1). The HGB known-answer test runs only on scikit-learn 1.9.1 and is skipped with that reason elsewhere.

## 2. Reproduction (lead's rule, 2026-12-07 04:58 SGT, before any G48 run)

The full triage took 238 minutes, against G48's 4-hour cap, so G48 re-runs a seeded subset.

- **Driver.** `rerun_g48.py` (this folder) binds the package's functions in place of the `walk.*` functions and the triage's own copies, both in `walk`'s namespace and in `triage_g46`'s. It runs inside every worker process. Then it runs the triage's unchanged task code (`triage_g46.run_task`) on the tasks below, writing under `data/planted_runs/g48_rerun/` (git-ignored). G46's stored files are not touched.
  - Bound to the package:
    - `daily_vol`, `cusum_events`, `ffd_weights`, `ffd`, `side_labels`, `uniqueness`, `year_start`, `first_oos_year`, `MetaModel`, `purged_folds`, `bet_size`, `shuffle_within`;
    - and the triage's `uniqueness_fast`, `Rotation`, `quantile_keep`, `past_keep`, `walk_forward`, `dollar_bar_closes`, `wilson`, `above_nominal`, `centred`, `probit_min_effect`.
  - Left as they are: the world generator, the feature state (`walk.series_state`, G49-specific) and the triage's scoring of trades into cells with its recorded test (`signals` `daily_ic` + `hac_mean_test`). None of these is on G48's list.
- **The subset, seeded as in G46.** Worlds are seeded by `[SEED, w]`, nulls by `[SEED, w, k, primary, gate]`, and each task gets the same κ (pilot.json), the same hold-free count and the same flags as `cmd_power`.

  | Task | Parts it covers |
  |---|---|
  | w 0, k 0 | (b) both primaries, both models, all scopes (pooled, longs, shorts, hold-free), the null checks (tilt, cluster), the side read (window), (c) C1 and C2, the window to 2021 |
  | w 1, k 1 | (b), side read, window to 2021 |
  | w 2, k 2 | (b), side read, (c), window to 2021 |
  | w 3, k 3 | (b), side read, window to 2021 |
  | w 4, k 4 | (b), side read, (c), window to 2021 |
  | w 59, k 0 | (b), null checks and window to 2021 on a strength-0 world from the 40-59 range (G46 ran (c) on worlds 0-39 only) |

  Together the six tasks cover every part, both primaries, both models and every grid step: 6 of 220 tasks, about 25 CPU minutes, run on 3 workers with nothing else heavy beside them.
- **Also compared (amendment, 2026-12-07, before any run).** Each task's null draws (`.npz`, 100 per gate and scope) bit for bit, and each task's settings against the stored ones. Every bound function goes through a call counter, so the output shows the package actually ran.
- **Equivalence step (amendment, 2026-12-07, before any run).** G46's final run used the whole-window side read only (lead's call B), so the six tasks never reach some pieces. These are compared directly, study code against the package, on G46's world 0 (synthetic), before any binding:
  - purged folds (only the dropped 5-fold side read calls them);
  - dollar bars (only part (a) calls them; here on synthetic prices x made-up volume);
  - G49's loop uniqueness (only part (a) and G46's selftest call it);
  - bet size and the within-group shuffle (G49's book code, not called by the triage);
  - the past-only cutoff against its brute force, and the rotation;
  - plus CUSUM, labels on both sides, fracdiff and the first out-of-sample year.

  Exact equality everywhere, with one exception: G49's loop uniqueness equals the package only up to summation order (prefix sums against a mean of 1/c), so it is held to G46's own selftest tolerance (rtol 1e-12, atol 1e-14). The package equals the triage's `uniqueness_fast` bit for bit. A difference is reported to the lead, like the subset.
- **Part (a) is not re-run.** It reads real data to 2021-12-31 (counts only). It is not a per-world row, its numbers enter the reads from the stored `real.json`, and it uses G49's loop uniqueness, which the package matches only up to summation order. The equivalence step covers its pieces on synthetic data.
- **Checks, row for row.**
  1. Each re-run row, written by G46's own writer (`write_worlds_csv`, 6 significant digits), equals the committed `triage_g46_worlds.csv.gz` row with the same (part, w, k, primary, model, scope), field by field as text.
  2. Each re-run row equals the stored full-precision row (`data/planted_runs/g46/tasks/w*_k*.json`), bit for bit, on every field.
  3. The row counts per task are equal.
- **Reads, rebuilt by the package.** The triage's `reads` runs with the package's `centred`, `wilson`, `above_nominal` and `probit_min_effect` bound in.
  1. From the stored full-precision rows of all 220 tasks, the result must equal `triage_g46.json`, `env` and `run_log` aside. Settings are taken from the JSON's own `settings` block.
  2. From the committed CSV, which is all a reader outside this machine has: every count, pass and verdict should equal the JSON, and floats should agree to about the CSV's 6 significant digits. The CSV does not carry `hold_free_names`, so its single value (a count) is taken from the JSON. Amendment (2026-12-07, before any run): read 2 is a reader's check, not a stop. Rounding to 6 significant digits moves means and fitted values in their last digits, and a Z within rounding of a bar could move one pass. I report every count, pass or verdict that differs and the largest float gaps.
- **Determinism and tolerance, fixed before the run.**
  - Neither model is random: logistic regression uses lbfgs, and HGB runs with `early_stopping=False` and `random_state=0` (no subsampling).
  - Threads are pinned to 1, as in G46.
  - The env equals G46's recorded env: Python 3.12.16, numpy 2.5.5, pandas 3.1.2, scipy 1.18.1, scikit-learn 1.9.1.
  - So the tolerance is zero: checks 1-3 and reads 1 must be exact.
  - **Stop.** If any value differs, I stop and report to the lead. A full re-run (about 4 hours) happens only on the lead's word.

## 3. Done

- The package and its tests; a short usage note (`docs/guides/afml_pipeline.md`).
- `CLAUDE.md` and `docs/repo_layout.md` list the package.
- A STRATEGY_TRACKER entry.
- Green pre-commit and the full unit suite.
- PR `RF-TEAM G48`, stacked on G57's branch (#219 is not merged yet). Opened, not merged.

## 4. Run log

| Step | When (SGT) | Commit | Result |
|---|---|---|---|
| Plan | 2026-12-07 | 44bf627 | committed and pushed before any run |
| Package, tests, driver; plan amended (equivalence step, null draws, read 2 a reader's check) | 2026-12-07 | 02eda41 | committed and pushed before any run; 38 unit tests pass |
| Equivalence step | 05:32 | 02eda41 | all equal: CUSUM (23,830 events, 40 ETFs), side labels (47,660), fracdiff (every d of the grid), purged folds (5 folds, 6,645 rows), dollar bars (49,884 bars, 104 ETFs), bet size, shuffle, past-only cutoff = brute force (2,997 trades), rotation, first out-of-sample year; package uniqueness = `uniqueness_fast` bit for bit, G49's loop within 3.0e-13 |
| Subset: 6 tasks, 3 workers | 05:33-05:40 | 02eda41 (3 doc files not yet committed, none read by the run) | **identical**: 152 rows, 4,964 fields, 0 differences; 92 null-draw arrays equal; task settings equal; the worlds CSV with the six tasks swapped in equals the committed one byte for byte (5,560 rows); 415 s wall |
| Reads rebuilt | 05:41 | 02eda41 | read 1 **identical**: every block of `triage_g46.json` but `env` and `run_log` (the env is equal too), and the rebuilt CSV equals the committed one; read 2 (CSV alone): no count, pass or verdict differs; of 1,652 floats 714 are bit-equal, the largest relative gap is 4.4e-4 (a near-zero mean, 0.001025 against 0.001026), the median 2.2e-8 |

## 5. Result

The package reproduces G46 exactly. The six seeded tasks give G46's rows bit for bit, with every bound function routed through the package. The call counters show it: `side_labels` 2,496 calls, `cusum_events`, `daily_vol` and `ffd` 1,248 each, `past_keep` 60, `Rotation` 46, `walk_forward` 30, `uniqueness_fast` 30, `quantile_keep` 28; in the reads, `centred` 30, `above_nominal` 30, `probit_min_effect` 12. No full re-run is needed. Outputs: `data/planted_runs/g48_rerun/` (`compare.json`, `reads_compare.json`, `equivalence.json`; git-ignored).
