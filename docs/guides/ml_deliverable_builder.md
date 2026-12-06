# Shared ML-backtest deliverable builder (G51)

<!-- 2026-12-06: created by researcher ml-deliverable-builder (G51; owner decisions DX69, DX79, DX85). -->
<!-- 2026-12-06: G51b (lead's request after G55 wired its outputs): base-rate reference fixed per AUC stratum (DX82), noise draws, reference notes, control and cross-run tables, per-book model outputs, large inputs outside git with a manifest. Schema stays ml_deliverable/1: every addition is optional. -->
<!-- 2026-12-06: G51c (lead's request: G55's page at weekly points was 26.8 MB): curves packed to a stated step, sample_every "week", the per-underlying view inflated one underlying at a time; a G55-size page is about 6,900 KB. Schema stays ml_deliverable/1. -->
<!-- 2026-12-06: G51d (lead's request, PP-126 and PP-127): daily.csv.gz written with no gzip time, so a rebuilt folder keeps its input hash; the per-underlying view draws the model outputs on one sub-panel per scale, each with its intuition line. Schema stays ml_deliverable/1. -->
<!-- 2026-12-07: G51e (lead's request after the owner could not tell simulated results from real runs): data_source real or synthetic, required; a synthetic page's title, banner, labels and charts say 假数据; a real page cites rows of its look log; every section, table and chart declares real or control; G49's and G50's pages of 2026-12-04 keep every byte and gain the mark as added lines (mark-old). Schema name stays ml_deliverable/1, but a folder from before G51e is refused until it states these. -->
<!-- 2026-12-07: G51e-b (lead): G50's two QuantStats tear sheets carry the same seven-line mark; legacy.OLD_PAGES lists four files. -->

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
python -m alpha_research.backtests.reporting.ml_deliverable validate <study>/deliverable   # schema check; a current page's source marks too (G51e)
python -m alpha_research.backtests.reporting.ml_deliverable build <study>/deliverable      # writes deliverable.html
python -m alpha_research.backtests.reporting.ml_deliverable synthetic <folder>             # test fixture, not a result
python -m alpha_research.backtests.reporting.ml_deliverable synthetic <folder> --g55-size  # the same at G55's size
python -m alpha_research.backtests.reporting.ml_deliverable mark-old <page>                # G49/G50's pages of 2026-12-04 only (G51e)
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
| `deliverable.json` | yes | `schema: "ml_deliverable/1"`; `kind` (`pack` or `ml`); `title`; `runs` (run folder names, in display order); `events` (default `events.json`); `notes` (plain sentences for the warning box: what is descriptive, what data was already seen, costs; the DX38 hold as counts only); `seen_from` (optional date: data on or after it was already seen); `intuition` (optional overrides, panel id → text); **`data_source`** (required since G51e: `real` or `synthetic`); `look` (a real page: the row number of the study's look log it shows, or a list of them; a synthetic page has none); `looks` (optional: the look log's path, relative to this folder or to the repo root; default `../data/looks.json`); `compare_basis` (with a `compare.csv`: `real`, `control`, or a map naming the basis of every section of `compare.csv`). See "Real run or made-up data" |
| `events.json` | yes | the DX69 key events from SPY alone, G50/G52 format: `rule`, `span`, `window_sessions`, `events[]` with `id, name, peak, trough, open, spy_return, sessions, window_start, window_end, clipped_start, clipped_end`. Committed before any strategy chart (the lead's check reads git history) |
| `compare.csv` | optional | the cross-run table shown above the runs, one column per run (two labels or two runs side by side). Long: `section`, `metric`, `run` (a `run_id` of this page), then either `value` or `book` + `stat` (a column of the builder's statistics table, e.g. `sharpe`, `max_drawdown`, `calmar`, `beta`, `spy_worst5_mean`; the builder fills the number from that run's own table and marks it †), optional `format` (`num`, `num3`, `pct`, `pct2`, `int`; default `num3`) and `note`. `deliverable.json` `compare` may name another file |
| `inputs_manifest.json` | written by the builder when a run has `inputs_dir` | one entry per large input kept outside git: `key` (`<run>/<file>`), `run`, `inputs_dir`, `file`, `rows`, `bytes`, `sha256`. Committed with the page; never edited by hand |
| `deliverable.html` | written by the builder | never edited by hand |

## A run folder `<study>/deliverable/<run>/`

One run folder per primary or label (G50: `trend`, `reversion`; G55: `l_cash`, `l_drift`).

| File | Required | Columns and units |
|---|---|---|
| `run.json` | yes | the book table (below) |
| `daily.csv.gz` (old name `daily_actual.csv.gz` accepted) | yes | one row per return day, ascending, unique: `date` (the close the return ends at), `position_date` (the close the positions were set at; earlier than `date`), `rf` (T-bill simple return that day), then for every book and both benchmarks `<id>__total` (total return at actual positions: unscaled, no leverage, net of costs and borrow, freed cash at the T-bill rate), `<id>__gross` (sum of absolute weights at `position_date`), `<id>__net` (sum of weights). Benchmarks: gross = net = 1. `n_eligible` (assets eligible at `position_date`) when `heat_scale` is `slot`. Other columns (for example `<id>__cost`) may be present; the builder ignores them |
| `assets.csv` | yes | `asset` (id, e.g. ticker), `name`, `class` (asset class for grouping), `class_order` (integer). Every asset of a weights or returns file appears once |
| `weights_<book>.parquet` (or `.csv.gz`, `.csv`) | yes, each strategy book | long: `date` (a `position_date`), `asset`, `weight` (held weight, signed, long > 0). Rows where the weight is 0 may be left out. Optional extra columns for the per-underlying view, named in `position_fields`, for example `target_weight`, `direction`, `p_m1`, `q`, `size`, `sigma`. A book shows the fields its own file has; a book without them (a reference book with no model) leaves them blank, and so does a date with no row |
| `asset_returns.parquet` | `ml` yes, `pack` optional | long: `date` (return day, as in `daily.csv.gz`), `asset`, `ret` (simple total return that day). The page draws each underlying's rebased price and its contribution $w \times (r - r_f)$ |
| `contrib_<book>.parquet` | optional | long: `date`, `asset`, `contribution` (excess over cash, net of that asset's costs and borrow). Replaces the computed contribution |
| `oos_m1_<model>.parquet` | `ml` | one row per out-of-sample event: `date` (t0), `asset`, `y` (class), `weight` (uniqueness), `test_year`, `p__<class>` for every class (`p__-1`, `p__0`, `p__1`); optional `ref_base__<class>` for every class: the base-rate reference of DX82, each asset's class shares among the labels that ended before the test year starts, **one value for the whole test year** (constant inside every AUC stratum, asset × test year; see "Model quality") |
| `oos_m2_<model>.parquet` | `ml`, meta-label models | one row per signal: `date`, `asset`, `y` (meta-label 0/1), `q`, `weight`, `test_year` |
| `references.csv` | `ml` | the controls' reference values: `model`, `metric` (`auc_within`, `auc_pooled`, `macro_f1`, `m2_auc`, `m2_f1`, ...), `reference` (`shuffled`, `base_rate`, `noise`, `full model`, ...), `value`, `sd`, `n_draws`, `note`. The note is shown beside its reference (for example "只作参照，不设线"); rows of other metrics get their own small table, so nothing in the file is left off the page |
| `importance.csv` | `ml` | `model`, `level` (`family` or `feature`), `name`, `value`, `lo`, `hi` (95% interval), `noise_median`, `noise_p95` (the B5 band), `below_power` (true/false), `note` (e.g. the pair a feature is read with) |
| `importance_noise.csv` | optional | the raw shuffled-label values behind the B5 band, long: `model`, `level`, `name` (a row of `importance.csv`), `draw`, `value`. The chart puts the draws, their median and the 95% point on each bar, and a table lists every value. `noise_median` and `noise_p95` must equal the draws' median and 95% point (numpy's linear rule, to 1e-6 relative); left empty, they are filled from the draws |
| `controls.csv` | optional (`pack` or `ml`) | portfolio-level control values, one row each: `name`, `value`, optional `line`, `pass_if` (`below`: passes when value < line; `above`: value > line; required with a line), `draws`, `note`, `format`, `pass`. The builder decides the pass from the line (a `pass` column must agree); a row without a line is a reference ("不设线（只作参照）"). Shown in its own section after the statistics |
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
| `position_fields` | extra columns of the weights files shown per underlying; each must be in at least one book's weights file and be one the page has a scale for: `target_weight`, `direction`, `p_m1`, `q`, `size`, `sigma`, `trade` (G51d; see "The per-underlying view") |
| `inputs_dir` | optional: where the run's large inputs live outside git, a repo-relative folder under `data/ml_deliverables/` (git-ignored), e.g. `data/ml_deliverables/g55/l_cash`. See "Large inputs outside git" |
| `files` | optional map from a file key to a study's own file name, paths relative to the run folder (looked up in `inputs_dir` too). Keys: `daily`, `assets`, `asset_returns`, `weights/<book>`, `contrib/<book>`, `oos_m1/<model>`, `oos_m2/<model>`, `references`, `importance`, `importance_noise`, `controls`, `derivation` |
| `extra_stats` | optional {`file`, `columns` {column: {`label`, `format`, `basis`}}}: study-specific columns added to the statistics table (G50: Sharpe before costs, annual cost, trade hit rate); `basis` (`real` or `control`) required since G51e |
| `case_books` | the books drawn in the case studies (default: the first two) |
| `sample_every` | which closes the per-underlying view keeps: a whole number of sessions (default 5), `"week"` (the last close of each calendar week, the close a weekly book trades at) or `"day"`; the first and last close always. The page counts each book's position changes that fall between two kept closes and says so (G51c) |
| `below_detection_power` | [{`what`, `where`}]: reads the controls marked; drawn in gray and labelled "低于检出能力" |
| `models`, `classes`, `bet_probability`, `f1_threshold`, `extra_tables` | `ml` only: [{id, name}]; e.g. [-1, 0, 1]; `m2` (model two's `q` sets the size) or `m1`; default 0.5; [{`file`, `title`, `note`, `basis`}], `basis` required since G51e: `real`, `control`, or a map naming the basis of every column of the file |

## Rules the builder enforces

On load (`SchemaError` names the file and the rule):
- every file the kind needs exists, every required column is there, no missing values in required columns;
- `daily.csv.gz`: dates ascending and unique; `position_date` earlier than `date`; gross ≥ |net|; benchmarks
  gross = net = 1;
- weights add up to the daily gross and net (within `weights_rounding`); no repeated (date, asset); every asset is
  in `assets.csv`; every weights date is a `position_date`;
- contributions plus `rf` add up to `<book>__total` (within 1e-6);
- every event lies inside the run's dates and its `spy_return` matches the SPY series to 2e-6;
- `ref_base__<class>` covers every class and does not move inside an AUC stratum (asset × test year) by more than
  1e-12 (G51b; why under "Model quality");
- `importance_noise.csv` names only rows of `importance.csv` and agrees with its band; `controls.csv` has `pass_if`
  wherever it has a line, and a `pass` column agrees with value against line; `compare.csv` names only runs of the
  page, gives `value` or `book` + `stat` (not both), and its books are books or benchmarks of that run;
- every `position_fields` entry is in some book's weights file and is one the page has a panel for
  (`schema.POSITION_FIELDS`; a new field needs its scale in `page.UNDER_PANEL` and an intuition line, G51d);
- `inputs_dir` is a repo-relative folder under `data/ml_deliverables/` (no absolute path, no `..`), and no file is
  both in the run folder and in `inputs_dir`;
- G51e: `data_source` is `real` or `synthetic`; a synthetic title starts with 【假数据·不是研究结果】 and cites no
  look; a real page's title says none of the made-up-data words, and its `look` rows exist in the look log, are real
  reads, are dated before the build and name a commit and a data cutoff; every run's last return date is on or
  before the latest cited cutoff; every `extra_tables` entry, `extra_stats` column and `compare.csv` section declares
  its basis (details in "Real run or made-up data").

On build (`BuildError` or `IntuitionError`):
- every panel has an intuition line (DX85). The default is the matching entry of section 直觉理解 of
  `docs/guides/ml_research_literature.md`; a study may override it in `deliverable.json` `intuition` with a number
  of its own. A panel with neither fails the build, and so does a text without a full sentence. Panels: `stacked`,
  `stats`, `baselines`, `tail`, `normal`, `cases`, plus `auc`, `f1`, `calibration`, `importance`, `derivation`,
  `underlying`, `under_prob`, `under_direction`, `under_vol` for `kind: ml` (the last three since G51d: a page built
  before it needs one rebuild before `lead deliverable` finds their lines), plus `compare` with a `compare.csv` and `controls` with any run's `controls.csv`;
- a `compare.csv` `stat` must be a numeric column of the builder's statistics table;
- the core statistics agree with quantstats to 1e-9 (Sharpe, Sortino, annual return, volatility, maximum drawdown,
  Calmar); a missing quantstats stops the build;
- one copy of plotly.js inside the page, no external script, link or frame, at most 10,000 KB (how the page stays
  under it: "Page size and packing" below);
- `sample_every` is a whole number of sessions, `"week"` or `"day"`;
- the label "回测，不是持仓，不是建议（backtest, not holdings, not advice）" on the page;
- G51e: the source banner at the top (red for made-up data, navy for a real run), a basis label beside every
  section, table and chart title, and on a synthetic page a 假数据 watermark across every chart;
- long and short in the colour-blind-safe pair (blue `#2166ac` long, orange `#e66101` short, gray flat).

The page carries a build stamp (`<meta name="ml-deliverable">`: schema, kind, input hash; `<script
id="build-stamp">` adds, since G51e, `data_source`, the cited `looks` (row, time in UTC, commit, data cutoff) and
`built`, the build time in UTC) and the numbers it shows as JSON. The input hash is SHA-256 over every input's key (its path in the deliverable folder, `<run>/<file>` for a
file in `inputs_dir`) and the SHA-256 of its content, in key order, so it can be recomputed from
`inputs_manifest.json` without the large files (G51b; a page built before G51b carries the older whole-file hash and
needs one rebuild). `lead deliverable --level backtest` rebuilds nothing: it reloads the folder, recomputes the hash
and fails a page older than its inputs.

The hash reads bytes, so a gzip file must not carry the time it was written. The builder's own writers
(`legacy.convert_run`, `synthetic`) write `daily.csv.gz` with `schema.GZIP` (`{"method": "gzip", "mtime": 0}`;
PP-126, G51d): the same table written twice has the same bytes, and the hash moves only when the data do. A study
that writes its own `.csv.gz` passes the same `compression=` to pandas.

## Real run or made-up data (G51e)

Lead's request, 2026-12-07, after the owner could not tell which results were based on simulation and which
on a real run. A self-test page built on made-up returns (SPY's worst drawdown −1.3%) had the same title as the real
G55 page and no word saying so; its HGB drawdowns read −5.8% and −0.0% where the real page reads −50% and −62%. Before
G51e only the author's own title words ("合成数据", "冒烟测试") told them apart. Now the builder states it, and a page
that does not cannot be built.

**Every page: `data_source`.** `deliverable.json` names `real` or `synthetic`; `validate` refuses a folder without it.

**A synthetic page** (made-up data: test fixtures, self-tests, page-size checks):
- its title starts with 【假数据·不是研究结果】 (`schema.SYNTHETIC_MARK`), and it cites no look;
- a red banner at the top, which stays on screen while the page scrolls: "【假数据·不是研究结果】 这一页的数都是编造的，只用来检查页面，不是任何研究的读数";
- every basis label reads 假数据, and every chart (the lazy case charts and the per-underlying view included) carries
  the same words as a slanted watermark.

**A real page** cites the reads its numbers come from: `look` is a row number of the study's look log
(`data/looks.json` beside the study's `deliverable/`, or the path in `looks`), or a list of them. A row's number is its
`n` when it has one, else its place in the list from 1. Each cited row must:
- exist;
- be a real read: no string in it says synthetic, self-test, dry-run, smoke-test, fake, 合成, 假数据, 自检, 冒烟 or
  编造 (`schema.NOT_REAL`);
- carry a time (`time_sgt` or `at` in Singapore time, `utc` in UTC) earlier than the build;
- name its commit (`commit` or `code_commit`, hex) and its data cutoff (`data_to` or `research_clock`, `YYYY-MM-DD`).

The real page's title says none of those words, and every run's last return date is on or before the latest cited
cutoff (a page cannot show data its looks did not read). The navy banner reads "真实运行 · 查看记录第 27、30、33 行 ·
提交 85073b4、6c6af5e、80c98e7 · 数据截止 2021-12-31、2025-09-30 · 回测，不是持仓，不是建议" (G55's), and hovering
over it names the look log.

**Real numbers and the ruler beside them: `basis`.** A real page also shows simulated controls: shuffled labels,
random-price worlds, a random bet gate, normal paths, a planted signal. Each section, table and chart says which it
is, with a label beside its title: 真实运行 (`real`), or 模拟对照（尺子，不是结果） (`control`, its numbers drawn gray).
A table that holds both is `mixed`: it shows both labels, and its control columns or rows are gray. The rule for a
column:
- `control`: a number that describes only the simulated world, such as the mean, spread and quantiles of the draws,
  the number of worlds, a calibration status;
- `real`: a number of the real run, or one that places it on the ruler, such as a percentile, a rank, the count of
  draws at or above the real value, a real-over-simulated ratio; bootstrap intervals of a real number, the base-rate
  reference and the matched baselines are real too.

Intuition, with G55's L-cash numbers: the logistic model's timing Sharpe of −0.267 is the real run; "0.040 ± 0.265"
beside it is the ruler, what 60 runs on shuffled labels give; "52 of 60 not below the real value" is real again,
because it says where −0.267 sits on that ruler.

Where each basis comes from:
- **The builder's own tables, sections and charts** carry theirs in code. The statistics table, baselines, tail and
  case studies are real; in the normal-model table the normal paths' median and 95% point drawdowns are control,
  and the normal VaR and ES are grayed inside their cells; the AUC and model-two tables gray their shuffled-label row; the references
  table (`references.csv`) and the portfolio controls (`controls.csv`) are control; the importance chart is mixed when
  it shows the noise band or draws, and their legend names end in （模拟对照）.
- **A study's own tables** declare theirs in the spec, never in the saved outputs: `extra_tables[i].basis` in
  `run.json` (`real`, `control`, or a map naming every column of the file), `extra_stats.columns[k].basis`, and
  `compare_basis` in `deliverable.json` for `compare.csv` (one basis, or a map naming every section). `validate`
  refuses a table without one, and a map that misses a column or names one the file lacks.
- **Known limit.** A study cell that holds both kinds, such as G55's `step10_normal.csv` "VaR99：实际 / 正态（比）",
  is declared by its column and so reads real; split such a column in the study's file to gray its normal part.

On a synthetic page every label reads 假数据 whatever the declaration says.

The page marks every `<table>`, section title and `.chart` with `data-basis="real|control|mixed"`.
`page.check_page(text, cfg, folder)` reads them back, item by item:
- **banner**: present, saying what the spec says (the banner's class, `data-source`, the build stamp and the page
  script agree), with the mark for made-up data, or for a real page "真实运行", every cited row, commit and cutoff, and
  "回测，不是持仓，不是建议";
- **title**: a synthetic title starts with the mark; a real title says none of the made-up-data words;
- **basis**: every table, section and chart declares real, control or mixed; a synthetic page has only 假数据 labels,
  a real page none;
- **look rows**: a real page's stamp cites the same rows as the spec and the look log, read again against the page's
  build time; a synthetic page cites none.

`lead deliverable --level backtest` reports these four items ("banner (G51e)", ...); `validate` runs them on a
`deliverable.html` that is current (its input hash matches the saved outputs) and says when the page is older.

**Pages made before the builder.** Real pages reached the owner on 2026-12-04, before the builder existed: G49's
walkthrough page, G50's DX69 pack and G50's two QuantStats tear sheets. They are marked, not rebuilt (see "Older
studies"); `lead deliverable` accepts that mark for those four files by name and for no other page, so any other
folder without `deliverable.json` still fails.

G55's declarations (`knowledge/studies/2026-12-04_afml_two_model/deliverable/`): `look` [27, 30, 33] (stage C's
training read, its four additions, the seen data's single read); `compare_basis` real; in both run folders control
columns in `main_timing.csv` (the 60 shuffled-label runs), `auc_reference.csv` (the random-price mean, half width,
spread and number of worlds), `gate_shift.csv` (the 500 shifts' quantiles, the calibration column and its status),
`step10_normal.csv` (the normal paths' drawdown) and `seen_timing.csv` (the shuffled-label reference), and
`b2_insample.csv` control as a whole; every other table real. Its rebuilt page matches the page before G51e in every
table cell (7,065), figure value and packed series; only the labels, the banner and the legend suffixes are new.

## Large inputs outside git (G51b)

Lead decision, 2026-12-06: input files of G55's size (about 120 MB per label) do not go into git. The page stays
reproducible without them:

- **Where the full files live.** Each run's large inputs (`daily.csv.gz`, `weights_*`, `asset_returns`, `oos_m1_*`,
  `oos_m2_*`, `contrib_*`) go to `data/ml_deliverables/<study>/<run>/` in the **main checkout**, the git-ignored
  shared state every worktree reads (like `data/backtest_runs/`; `core.paths.shared_path`). `run.json` names that
  folder in `inputs_dir`, repo-relative. A worktree may hold its own copy under the same path; the builder looks in
  the run folder first, then in `inputs_dir` of this checkout, then of the main checkout.
- **What stays in git.** The study's `deliverable/`: `deliverable.json`, `events.json`, `compare.csv`, the page, the
  manifest, and per run `run.json`, `assets.csv`, `references.csv`, `importance.csv`, `importance_noise.csv`,
  `controls.csv`, `derivation.json` and the small tables of `extra_stats` and `extra_tables`.
- **The manifest.** `build` reads the full folder and writes `inputs_manifest.json` beside the page: file, rows,
  bytes and SHA-256 of every file under each `inputs_dir`. The file is deterministic (no time stamp), so an unchanged
  rebuild leaves git clean. Commit it with the page.
- **The lead's check.** `lead deliverable --level backtest` compares the SHA-256 of each large input on the machine
  with the manifest; for one that is not here, the manifest's hash stands in. With every large input here it
  reloads and checks the whole folder, as `validate` does. Without some of them it checks `deliverable.json`, each
  `run.json` and `events.json`, and the other files in git only through the page's input hash: they were checked
  when the page was built, and a table changed since makes the page out of date. The items "saved outputs" and
  "large inputs" say which: "checked against the full files: all n ..." or "checked against the manifest only: k of
  n ... are not on this machine". A large input that differs from the manifest, or one under `inputs_dir` the
  manifest does not list, fails the item, and the page is then out of date.
- **Durability.** The main checkout's `data/` is not backed up by git. The manifest's SHA-256 lets anyone check a
  restored copy; keep the files until the study's verdict is recorded.

## Page size and packing (G51c)

Lead's request, 2026-12-06: at G55's size (104 ETFs, 2006 to 2025-09, two labels, five books, the model outputs of
every position) the page with the per-underlying view at every fifth session was 26.8 MB, and G55 got under the cap
only by keeping every 21st session and two fields. DX79 allows the per-underlying series at the book's trading
frequency, and weekly books need weekly points so that every entry, exit and reversal shows. The page now carries
every field at weekly points for every book:

- **Rounded to a stated step.** Each value is kept as a whole number of steps of its field; the page lists every step
  under the stacked chart, and hover shows as many digits as the step. The statistics, the baselines and the case
  tables are computed from the unrounded saved outputs before anything is rounded.

  | Field | Step | Hover |
  |---|---|---|
  | rebased price | 0.0001 of its log (0.01% of the price) | 4 significant digits |
  | cumulative contribution | 0.01% NAV | `0.00%` |
  | held weight, target weight, trade | 0.01% NAV; a weight that is not zero keeps at least one step, so no entry or exit is rounded away | `0.00%` |
  | `p_m1`, `q`, `size` | 0.001 | `0.000` |
  | `sigma` (annual) | 0.1% | `0.0%` |
  | `direction` | 1 | integer |
  | book equity (daily) | 0.00001 of its log (0.001%); the drawdown is drawn from it as the statistics define it | `0.000` |
  | position heatmap (daily) | a whole percent, as before | |

- **Coded small, then gzipped.** A series is kept the cheapest of three ways: its changes from one point to the next;
  its difference from an earlier series with the same step (a target weight against the weight held from the same
  close); or, for a cumulative contribution, its changes less the weight held times the change in log price, worked
  in whole steps with integers only so the page script gets the same numbers (a contribution is weight times return,
  so little is left). A series equal to an earlier one is kept once, also across runs (an underlying's price). Each
  number is a zigzag varint (0 for a blank); one underlying's series from every run are gzipped together and written
  as base-85 text (five characters for four bytes, where base64 needs 5⅓; its alphabet has no `@`, so packed text can
  never read as an `@import`, which the lead's check refuses). The heatmap is kept day after day as each day's
  change; the dates as the first one and the gaps; the statistics tables, model figures and case notes of each run as
  one packed text. Code: `ml_deliverable/pack.py`, with the page script's decoders written in Python for the tests.
- **Inflated when shown.** The page inflates one underlying when it is selected (about 15 ms) and a run's tables when
  the run is shown. It needs the browser's `DecompressionStream`: Chrome and Edge 80+, Firefox 113+, Safari 16.4+;
  an older browser gets a message saying so.
- **Sampling stated.** With `sample_every: "week"` the per-underlying view keeps the last close of each calendar week,
  the close a weekly book trades at, plus the first and last close. The page counts, per book, the position changes
  that fall between two kept closes ("每次调仓都落在取样点上" when there are none).
- **Every trade marked.** The weight panel marks an entry (▲, from flat), an exit (×, to flat) and a reversal (◆, long
  to short or back with no flat close between) at each kept close. A book that holds an underlying throughout and
  only changes side would otherwise show no marker at all.

Size at G55's scale (`synthetic.scale`: 104 ETFs, two labels, five weekly books, six model outputs; real G55 keeps
five of them, so its page comes out smaller):

| | Size |
|---|---|
| before G51c: every fifth session, float32 | 30,716 KB |
| G51c: every weekly point, every field, every book | 6,902 KB (plotly.js 7.2, Python 3.12 env; 6,425 KB with plotly.js 5.18, Python 3.10) |
| G51d: the same, model outputs on one sub-panel per scale | 6,907 KB (the layout code and three intuition lines) |
| of which plotly.js | 1,793 KB |
| of which the per-underlying view (both runs) | 3,880 KB |
| of which the heatmaps, 2 runs × 5 books | 921 KB |
| of which equity curves, tables and figures, dates, the rest | about 310 KB |

`tests/unit/test_ml_deliverable.py::test_page_at_g55_size_stays_under_the_cap` builds that fixture and fails above
the cap. A study larger than this lists fewer `position_fields`, samples less often or shows fewer books; the build
error names those three.

## The per-underlying view

Picking an underlying (逐只看) replaces the book's stacked chart with one chart of that underlying, panels from top
to bottom:

| Panel | What it draws | Axis |
|---|---|---|
| price | the rebased price, start = 1 | log |
| contribution | cumulative $w \times (r - r_f)$ to the book | % NAV |
| weights | the held weight (solid), the target weight (dotted), a `trade` (thin); ▲ entry, × exit, ◆ reversal | % NAV |
| probabilities and bet size | `p_m1`, `q`, `size` | 0 to 1, a tick every 0.25 (wider only if a value lies outside) |
| direction | `direction` as steps | −1 short, 0 no bet, +1 long |
| annual volatility | `sigma` | from 0, in % |

PP-127, G51d: before, `p_m1`, `q` and `size` (0 to 1), `direction` (−1 to +1) and `sigma` (about 0.1 to 0.4)
shared one axis. Now each scale reads on its own axis; `page.UNDER_PANEL` maps each field to its panel, and the
values drawn are the same as before.
- A sub-panel shows only when the book has a field for it. The first one's title names the listed fields this book
  lacks (a book without `q` and `size` shows only `p_m1` in the top sub-panel).
- A book with none of them, such as a reference book, gets one note panel naming the fields other books have. The
  dates stay at the bottom (before G51d, Plotly dropped the empty panel's axis and drew the dates under the price).
- Under the chart the page shows the intuition line (DX85) of each sub-panel drawn: panels `under_prob`,
  `under_direction`, `under_vol`, defaults in section 直觉理解 of `docs/guides/ml_research_literature.md`, a study's
  own text in `deliverable.json` `intuition`. The book view hides them.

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
- The base-rate reference (`ref_base__<class>`) is scored the same way. It must be fixed within every AUC stratum:
  the class share among the asset's labels that **ended before the test year starts** (DX82), one value for the whole
  year (the all-asset share for an asset with no finished label yet). Inside a stratum it then gives every event the
  same score, so its within-stratum AUC is 0.5 by construction and the page says so; its pooled AUC and F1 still read
  what the base rate alone knows. A running share of the labels seen up to $t_0$ is wrong here: inside a stratum it
  moves against the labels still to come there (a pair's earlier label enters the later event's score), so it reads
  below 0.5 by construction, 0.22 (L-cash) and 0.21 (L-drift) on G55's synthetic random walks and 0.38 in the
  builder's test (50 i.i.d. labels per stratum). `validate` refuses a `ref_base__` column that moves inside a stratum.
- F1, precision, recall and the confusion matrix (scikit-learn), against the references in `references.csv`.
- Calibration: ten equal-frequency bins of the probability that sets the size, with the Brier score and log loss.
- Importance: out-of-sample permutation importance with its 95% interval and the noise band (its 95% point and
  median); with `importance_noise.csv`, every shuffled-label value sits on its bar and is listed in a table; reads
  marked below detection power are gray.
- Controls: `controls.csv` values against their lines (portfolio level, e.g. the timing Sharpe on shuffled labels
  against its 0.25 line), the builder's pass or "不设线（只作参照）", and the number of draws.

## G55's file names

G55's plan item AJ keeps its outputs with its own names: `oos_m1_<label>_<model>.parquet`,
`oos_m2_<label>_<model>.parquet`, `importance_<label>.parquet`, `positions_<label>_<book>.parquet`,
`contrib_<label>_<book>.parquet`. The large ones go to the run's `inputs_dir` (above) and the builder reads them by
name through `run.json` `files`, for example `"inputs_dir": "data/ml_deliverables/g55/l_cash"` with
`"files": {"oos_m1/logistic": "oos_m1_l_cash_logistic.parquet", "weights/gate": "positions_l_cash_gate.parquet"}`.
The B5 draws go to `importance_noise.csv` (`level` `family` for the groups), the portfolio controls to
`controls.csv`, and the two labels' side-by-side numbers to `compare.csv` in the deliverable folder.
What those files need for the builder: `date` and `asset` as strings (not calendar positions and column numbers),
the class probabilities named `p__-1`, `p__0`, `p__1`, the held weight named `weight`, one `contribution` column in
`contrib_*` (excess, net of costs), and importance as the long table above (the 1,000 draws can stay in G55's own
file).

## Older studies

`legacy.convert_run` turns a G50-style folder (`daily_actual.csv.gz`, `positions.npz` with per-slot integers) into a
run folder; `legacy.g50(out)` does it for `knowledge/studies/2026-12-04_afml_walkthrough/`. Since G51d it writes
`daily.csv.gz` with no gzip time, so every rebuild of the G50 folder has the same input hash; the hash changed once
against folders built before. The rebuilt G50 page
matches the committed statistics to the eight significant digits G50 wrote (`tests/unit/test_ml_deliverable.py`).
Since G51e the converted folder is `data_source: real` with `look` [2, 3], the two real-data runs of G50's
`data/looks.json` (commit c5dab54, research clock 2025-09-30), and its `extra_stats` columns are real.

**Old pages keep every byte and gain a source mark (G51e, lead 2026-12-07).** G49's `page.html`, G50's
`deliverable/deliverable.html` and G50's two QuantStats tear sheets (`deliverable/tearsheet_trend_gate_hgb.html`,
`deliverable/tearsheet_reversion_gate_logistic.html`; G51e-b) in `knowledge/studies/2026-12-04_afml_walkthrough/` are
the real pages the owner received on 2026-12-04. They are not rebuilt: the builder's page would add readings (matched baselines, tail,
normal-model diagnostics) to real results already read, and change a page the owner has seen.
- `legacy.OLD_PAGES` lists exactly these four files, each with the SHA-256 and commit of the file as committed (all
  byte-identical to the versions merged on 2026-12-04, PR #204 and PR #205), the look rows it comes from (2 and 3,
  commit c5dab54, cutoff 2025-09-30) and the already-seen part of its data (2022-01 to 2025-09). The tear sheets have
  no sticky bar of their own; their `<body onload="save()">` line is followed by the same seven lines. Their two
  columns are floats that `<body>` does not contain (`<body>` is 162 px tall on a 4,900 px page), and a sticky banner
  cannot leave its parent's box, so it would scroll away after the first 160 px. Their entries set `flow_root`, which
  adds `body{display:flow-root}` to the mark's style line: `<body>` then contains its columns, and the banner stays on
  screen. Checked in the browser at 1024 px: all 7,020 and 8,798 elements keep their position and size, and the only
  change is 10 px more blank space at the very bottom, where `<body>`'s own 30 px margin now sits below the columns.
  G49's and G50's pages keep their mark as merged.
- `mark-old <page>` adds seven whole lines right after the line that opens `<body>`: a first and a last comment line,
  `<meta name="data-source" content="real">`, a JSON block (`id="data-source"`: the look rows, their commit and cutoff,
  the original hash and commit), the banner's style (it also moves the page's own sticky bar below the banner), the
  banner "真实运行 · 查看记录第 2、3 行（c5dab54）· 数据截止 2025-09-30（含看过的 2022-01 至 2025-09）· 回测，不是持仓，不是建议",
  and a one-line script that measures the banner's height. Every original line stays as it was: `git diff --numstat`
  shows `7 0` for each page, and the page minus those lines is byte for byte the committed page. The mark has no time
  stamp, so marking again gives the same bytes; a page already marked is checked and left as it is; a page whose bytes
  differ from the recorded hash, or any page not on the list, is refused.
- `lead deliverable --level backtest --folder <folder>` on a folder without `deliverable.json` checks the listed pages
  in it: listed, original bytes (the page minus the mark has the recorded hash, the mark sits right after the `<body>`
  line), look rows (exist, are real reads, predate the page's commit), banner, machine mark, and self-contained (the
  added lines load nothing from outside and are exactly what `mark-old` writes). A folder with no listed page fails
  as before.
