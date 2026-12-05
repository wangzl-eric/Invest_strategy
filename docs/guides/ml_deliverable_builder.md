# Shared ML-backtest deliverable builder (G51)

<!-- 2026-12-06: created by researcher ml-deliverable-builder (G51; owner decisions DX69, DX79, DX85). -->

One module builds the owner-facing pages of an ML backtest from saved outputs, so every study ships the same page
and no study writes page code: `alpha_research/backtests/reporting/ml_deliverable/`. It makes two pages from one
folder layout:

- **`kind: pack`**, the DX69 backtest deliverable: the stacked chart, the statistics tables and the key-event case
  studies, from weights, returns, a benchmark and the events.
- **`kind: ml`**, the DX79 ML results page: model quality out of sample, the model-to-position derivation, the
  stacked chart with the interactive per-underlying view, then the DX69 statistics and case studies.

What the page must show and why is in `docs/guides/ml_research_process.md` (DX69, DX79). This guide is the folder
schema, the rules the builder enforces and the commands. The builder reads saved outputs only: it refits nothing,
reads no market data and makes no network call.

## Commands

```bash
python -m alpha_research.backtests.reporting.ml_deliverable validate <study>/deliverable   # schema check only
python -m alpha_research.backtests.reporting.ml_deliverable build <study>/deliverable      # writes deliverable.html
python -m alpha_research.backtests.reporting.ml_deliverable synthetic <folder>             # test fixture, not a result
python -m alpha_research.lead deliverable --level backtest --folder <study>/deliverable     # the lead's check
```

Exit codes: 0 done, 1 the folder breaks the schema or a page rule (the message names the file and the rule), 2 the
command could not run. `build --paths N` sets the number of normal-model paths (default 10,000).

In Python: `from alpha_research.backtests.reporting.ml_deliverable import build, load_deliverable, matched_book`.

## Units

Returns are simple daily returns as decimals (0.0012 = 0.12%). Weights and exposures are fractions of NAV (1.0 =
100%). Dates are ISO `YYYY-MM-DD` session dates.

## The deliverable folder `<study>/deliverable/`

| File | Required | What |
|---|---|---|
| `deliverable.json` | yes | `schema: "ml_deliverable/1"`; `kind` (`pack` or `ml`); `title`; `runs` (run folder names, in display order); `events` (default `events.json`); `notes` (plain sentences for the warning box: what is descriptive, what data was already seen, costs; the DX38 hold as counts only); `seen_from` (optional date: data on or after it was already seen); `intuition` (optional overrides, panel id → text) |
| `events.json` | yes | the DX69 key events from SPY alone, G50/G52 format: `rule`, `span`, `window_sessions`, `events[]` with `id, name, peak, trough, open, spy_return, sessions, window_start, window_end, clipped_start, clipped_end`. Committed before any strategy chart (the lead's check reads git history) |
| `deliverable.html` | written by the builder | never edited by hand |

## A run folder `<study>/deliverable/<run>/`

One run folder per primary or label (G50: `trend`, `reversion`; G55: `l_cash`, `l_drift`).

| File | Required | Columns and units |
|---|---|---|
| `run.json` | yes | the book table (below) |
| `daily.csv.gz` (old name `daily_actual.csv.gz` accepted) | yes | one row per return day, ascending, unique: `date` (the close the return ends at), `position_date` (the close the positions were set at; earlier than `date`), `rf` (T-bill simple return that day), then for every book and both benchmarks `<id>__total` (total return at actual positions: unscaled, no leverage, net of costs and borrow, freed cash at the T-bill rate), `<id>__gross` (sum of absolute weights at `position_date`), `<id>__net` (sum of weights). Benchmarks: gross = net = 1. `n_eligible` (assets eligible at `position_date`) when `heat_scale` is `slot`. Other columns (for example `<id>__cost`) may be present; the builder ignores them |
| `assets.csv` | yes | `asset` (id, e.g. ticker), `name`, `class` (asset class for grouping), `class_order` (integer). Every asset of a weights or returns file appears once |
| `weights_<book>.parquet` (or `.csv.gz`, `.csv`) | yes, each strategy book | long: `date` (a `position_date`), `asset`, `weight` (held weight, signed, long > 0). Rows where the weight is 0 may be left out. Optional extra columns for the per-underlying view, named in `position_fields`, for example `target_weight`, `direction`, `p_m1`, `q`, `size`, `sigma` |
| `asset_returns.parquet` | `ml` yes, `pack` optional | long: `date` (return day, as in `daily.csv.gz`), `asset`, `ret` (simple total return that day). The page draws each underlying's rebased price and its contribution $w \times (r - r_f)$ |
| `contrib_<book>.parquet` | optional | long: `date`, `asset`, `contribution` (excess over cash, net of that asset's costs and borrow). Replaces the computed contribution |
| `oos_m1_<model>.parquet` | `ml` | one row per out-of-sample event: `date` (t0), `asset`, `y` (class), `weight` (uniqueness), `test_year`, `p__<class>` for every class (`p__-1`, `p__0`, `p__1`); optional `ref_base__<class>` (each asset's past class shares as of t0) |
| `oos_m2_<model>.parquet` | `ml`, meta-label models | one row per signal: `date`, `asset`, `y` (meta-label 0/1), `q`, `weight`, `test_year` |
| `references.csv` | `ml` | the controls' reference values: `model`, `metric` (`auc_within`, `auc_pooled`, `macro_f1`, ...), `reference` (`shuffled`, `base_rate`, `noise`), `value`, `sd`, `n_draws`, `note` |
| `importance.csv` | `ml` | `model`, `level` (`family` or `feature`), `name`, `value`, `lo`, `hi` (95% interval), `noise_median`, `noise_p95` (the B5 band), `below_power` (true/false), `note` (e.g. the pair a feature is read with) |
| `derivation.json` | `ml` | `timing` (one sentence), `steps` [{`name`, `latex`, `numbers`, `plain`}], `example` {`asset`, `date`, `rows` [[what, value]]}, `exposure` [{`step`, `avg_gross`}] |
| `case_sentences.json` | optional | `{event id: {book id: sentence}}`; replaces the generated case sentences (used for G50's own) |

### `run.json`

| Key | What |
|---|---|
| `run_id`, `title`, `label`, `model`, `window` {start, end} | names shown on the page |
| `books` | [{`id`, `name`, `reference` (the book or benchmark the exposure-matched baseline scales; default `equal_weight`), `color` (optional), `visible` (default true)}]: the book table is a parameter, any number of books |
| `benchmarks` | exactly `spy` and `equal_weight`, each {`id`, `name`} |
| `heat_scale` | `slot` (the heatmap shows weight × `n_eligible`, a percent of one equal slot; needs `n_eligible`) or `max` (a percent of the book's largest weight) |
| `weights_rounding` | tolerance of the weights-add-up check when the saved weights are rounded (default 1e-6) |
| `position_fields` | extra columns of the weights files shown per underlying |
| `files` | optional map from a file key to a study's own file name, paths relative to the run folder. Keys: `daily`, `assets`, `asset_returns`, `weights/<book>`, `contrib/<book>`, `oos_m1/<model>`, `oos_m2/<model>`, `references`, `importance`, `derivation` |
| `extra_stats` | optional {`file`, `columns` {column: {`label`, `format`}}}: study-specific columns added to the statistics table (G50: Sharpe before costs, annual cost, trade hit rate) |
| `case_books` | the books drawn in the case studies (default: the first two) |
| `sample_every` | sampling step of the per-underlying view in sessions (default 5) |
| `below_detection_power` | [{`what`, `where`}]: reads the controls marked; drawn in gray and labelled "低于检出能力" |
| `models`, `classes`, `bet_probability`, `f1_threshold`, `extra_tables` | `ml` only: [{id, name}]; e.g. [-1, 0, 1]; `m2` (model two's `q` sets the size) or `m1`; default 0.5; [{`file`, `title`, `note`}] |

## Rules the builder enforces

On load (`SchemaError` names the file and the rule):
- every file the kind needs exists, every required column is there, no missing values in required columns;
- `daily.csv.gz`: dates ascending and unique; `position_date` earlier than `date`; gross ≥ |net|; benchmarks
  gross = net = 1;
- weights add up to the daily gross and net (within `weights_rounding`); no repeated (date, asset); every asset is
  in `assets.csv`; every weights date is a `position_date`;
- contributions plus `rf` add up to `<book>__total` (within 1e-6);
- every event lies inside the run's dates and its `spy_return` matches the SPY series to 2e-6.

On build (`BuildError` or `IntuitionError`):
- every panel has an intuition line (DX85). The default is the matching entry of section 直觉理解 of
  `docs/guides/ml_research_literature.md`; a study may override it in `deliverable.json` `intuition` with a number
  of its own. A panel with neither fails the build, and so does a text without a full sentence. Panels: `stacked`,
  `stats`, `baselines`, `tail`, `normal`, `cases`, plus `auc`, `f1`, `calibration`, `importance`, `derivation`,
  `underlying` for `kind: ml`;
- the core statistics agree with quantstats to 1e-9 (Sharpe, Sortino, annual return, volatility, maximum drawdown,
  Calmar); a missing quantstats stops the build;
- one copy of plotly.js inside the page, no external script, link or frame, at most 10,000 KB;
- the label "回测，不是持仓，不是建议（backtest, not holdings, not advice）" on the page;
- long and short in the colour-blind-safe pair (blue `#2166ac` long, orange `#e66101` short, gray flat).

The page carries a build stamp (`<meta name="ml-deliverable">`: schema, kind, SHA-256 of every input file) and the
numbers it shows as JSON. `lead deliverable --level backtest` rebuilds nothing: it reloads the folder, compares the
stamp's hash with the files and fails a page older than its inputs.

## The statistics

$r_t$ is a book's total return, $r^f_t$ the T-bill return, $x_t = r_t - r^f_t$ the excess return (set to 0 when
$|x_t| \le 10^{-12}$), $T$ the number of days and $E_t = \prod_{s \le t}(1 + r_s)$ the equity, $E_0 = 1$.

| Statistic | Definition |
|---|---|
| Sharpe | $\sqrt{252}\, \bar{x} / s_x$ |
| Sortino | $\sqrt{252}\, \bar{x} \big/ \sqrt{\tfrac{1}{T}\sum_t \min(x_t, 0)^2}$ |
| Annual return | $E_T^{252/T} - 1$ |
| Volatility | $\sqrt{252}\, s_r$ |
| Maximum drawdown | $\min_t E_t / \max_{s \le t} E_s - 1$, with the peak and trough dates; the start counts as a peak |
| Calmar | annual return / \|maximum drawdown\| |
| Hit rate (days) | share of days with $x_t > 0$ among days with $x_t \neq 0$ |
| Beta, alpha to SPY | OLS of $x_t$ on SPY's excess return, Newey-West errors with 21 lags; alpha × 252. Down- and up-market betas on SPY's down and up days |
| SPY's worst 5% days | the book's mean return on the days SPY's total return is in its lowest 5% |
| Each SPY 15%+ leg | the book's compound return from the event's peak close to its trough close |
| Monthly skew, worst month | skew of calendar-month compound returns; the worst month and its month |

The core columns, the conventions (excess returns on the daily T-bill series, 252 days a year) and the quantstats
cross-check are G50's. `core.performance.compute_performance_metrics` is not used: it takes one constant annual
risk-free rate and divides the Sharpe ratio's excess mean by the raw return's standard deviation, which would change
the committed G50 numbers.

### Matched baselines (PP-117, PP-118, PP-119)

Every strategy book is compared with two books of the same size. Freed capital always sits in cash at the T-bill
rate, in one shared, tested function:

$$ b_t = r^f_t + k\,(r^{\mathrm{ref}}_t - r^f_t) $$

- **Exposure-matched**: the book's `reference` (default the equal-weight hold) with $k$ = the book's average gross
  over the reference's average gross.
- **Beta-matched**: SPY with $k$ = the book's full-period beta to SPY.

Scaling the whole return, $k \, r^{\mathrm{ref}}_t$, would also scale the cash yield and lose $(1-k)\,r^f_t$ every
day (the lead's read of 2026-12-04 did this). The baselines table shows Sharpe, maximum drawdown, Calmar and average
gross of the book and both baselines side by side.

### Normal-model diagnostics

- **Drawdown percentile**: daily log returns drawn i.i.d. normal with the book's own mean and standard deviation,
  same length, 10,000 paths, seed 20261204; the percentile is the share of simulated maximum drawdowns smaller than
  the actual one. Near 1: fatter tails or more persistence than a normal book with that Sharpe would show.
- **VaR and ES ratios**: the real 99% one-day VaR and expected shortfall of the daily log returns over the normal
  values $z_{0.99}\,s - m$ and $\varphi(z_{0.99})/0.01 \cdot s - m$ ($z_{0.99} = 2.326$, ES factor 2.665).

### Model quality (`kind: ml`)

- AUC within asset and test year: per stratum (one asset's events in one test year), weighted by uniqueness; the
  page reports the uniqueness-weighted mean over strata and the number of strata skipped for lacking a class. Pooled
  AUC beside it. For three classes the score is $P(+1) - P(-1)$ for the $+1$-versus-$-1$ pairs; one-versus-rest
  macro AUC beside it.
- F1, precision, recall and the confusion matrix (scikit-learn), against the references in `references.csv`.
- Calibration: ten equal-frequency bins of the probability that sets the size, with the Brier score and log loss.
- Importance: out-of-sample permutation importance with its 95% interval and the noise band; reads marked below
  detection power are gray.

## G55's file names

G55's plan item AJ keeps its outputs under `data/` with its own names: `oos_m1_<label>_<model>.parquet`,
`oos_m2_<label>_<model>.parquet`, `importance_<label>.parquet`, `positions_<label>_<book>.parquet`,
`contrib_<label>_<book>.parquet`. The builder reads them where they are through `run.json` `files`, for example
`"files": {"oos_m1/logistic": "../../data/oos_m1_l_cash_logistic.parquet", "weights/gate": "../../data/positions_l_cash_gate.parquet"}`.
What those files need for the builder: `date` and `asset` as strings (not calendar positions and column numbers),
the class probabilities named `p__-1`, `p__0`, `p__1`, the held weight named `weight`, one `contribution` column in
`contrib_*` (excess, net of costs), and importance as the long table above (the 1,000 draws can stay in G55's own
file).

## Older studies

`legacy.convert_run` turns a G50-style folder (`daily_actual.csv.gz`, `positions.npz` with per-slot integers) into a
run folder; `legacy.g50(out)` does it for `knowledge/studies/2026-12-04_afml_walkthrough/`. The rebuilt G50 page
matches the committed statistics to the eight significant digits G50 wrote (`tests/unit/test_ml_deliverable.py`).
