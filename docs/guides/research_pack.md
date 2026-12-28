# Research pack: a replayable notebook and a report for every test

*WP-2.8, owner decision DX14 (2026-11-07). Part 1: quick screens. Part 2: conditional screens,
formal reviews and the native replay. Part 3: the notebook ↔ report sync (save hook, exploration
addendum, versioned re-runs) and `ideas fork`.*

Every test leaves two synced views of one run:

| | where | what |
|---|---|---|
| **Saved stages** | `data/signal_runs/<signal_id>/<spec_hash>/stages/` (git-ignored) | the output of each pipeline step, with a manifest of content hashes and the run **fingerprint** |
| **Notebook** | next to the spec (clean, committed); executed copy + HTML beside the run | a replay: imports the production code and re-runs the pipeline step by step, asserting each step equals its saved stage |
| **Report** | `report.md` + `report_assets/` next to the spec | spec, verdict and its conditions, primary result, books, charts (the books' cumulative return, and a condition test's growth and drawdown, with every book at 10% volatility a year, each multiple under the chart and the books as run behind the fold 原样; DX162, G275, G276), the native replay |

Where each test's pack lives:

| test | spec | pack folder | stages |
|---|---|---|---|
| quick screen | `research/signals/<id>/signal.yaml` | same folder | `data/signal_runs/<id>/<hash>/stages/` |
| conditional screen | `research/conditions/<id>/condition.yaml` | same folder | `data/signal_runs/<id>/<hash>/stages/` |
| formal review | `research/pool/<id>/manifest.yaml` | `research/pool/<id>/runs/<run_id>/` (+ the run's `manifest_snapshot.yaml`) | `data/backtest_runs/<run_id>/stages/` |

## One place to see everything

```bash
make research      # rebuild the index + browser, serve both with the home page on :8765, JupyterLab on :8888
make home          # only the server: home page and browser
```

`http://localhost:8765/` is the owner's home page, read live ([guide](research_home_page.md)); the research browser keeps
its address, `/research_browser/index.html`. `python -m alpha_research.research_pack index --browser-only` rebuilds only the browser (git-ignored, no tracked file); the
server does it itself when `origin/main` moves. A card's one HTML report, and how `build` / `sync` make the page of
`report.md` (G224), are in the [home page guide](research_home_page.md#one-report-per-card-g224-owner-decision-dx173). (By hand: `python -m alpha_research.research_pack index`,
`python -m alpha_research.research_pack home serve`, `make lab`.) The same links sit at the top of the Notion Project Hub (*快捷入口 · Quick links*).

**Charts are interactive** (plotly) in the notebooks and in the browser: zoom, hover for values,
click a legend entry to hide a series, double-click to isolate it. `report.md` on GitHub keeps
static PNGs (GitHub cannot run plotly); they are drawn from the same stages with the same data
preparation, and the browser's Report tab swaps each one for its interactive twin.

* [`alpha_research/research/RESEARCH_INDEX.md`](../../alpha_research/research/RESEARCH_INDEX.md)
  (committed, readable on GitHub): every recorded test with verdict, primary result, native replay,
  re-runs and forks, linked to its report and notebook.
* **The research browser** (`data/research_browser/`, local, git-ignored): an overview of every test
  and one page per test with three tabs — **Report**, **Intermediate stages** (every stage from
  `01_data` to `06_verdict`: shape, dates, a preview chart, the last rows; JSON stages expand) and
  **Replay notebook** (the executed copy). **▶ Open the notebook in JupyterLab** opens the test's
  notebook live in the always-on JupyterLab, logged in, through the home page's server (G256,
  [guide](research_home_page.md)); files the report links to (spec, pre-registration) open there too. That JupyterLab
  works on a copy that follows main; to edit the report itself use `make lab` in the repository. Set `RESEARCH_LAB_URL`
  (an address that a repo path can follow) to use another JupyterLab.

## The stages

| stage | holds |
|---|---|
| `01_data` | every bundle frame the signal saw (lake data, point in time, cut at the research clock) |
| `02_features` | the intermediates the signal records with `trace.record` (e.g. carry and roll-down) |
| `03_scores` | the signal's scores |
| `04_eval` | labels (`fwd_excess_primary`), the daily IC series, baseline ICs, residual scores, the whole battery (`battery.json`) |
| `05_portfolio` | the books: signal, equal-weight, long-flat or top-k, each baseline |
| `05b_native` | the books on the native event-driven engine (see below) |
| `06_verdict` | verdict, the three checks, the BH-adjusted p as the ledger gave it at run time |

For a conditional screen, `02_features` holds the conditioner's legs (`x.<signal>.<name>`), its
combined forecast and the gate; `03_scores` the ungated and gated target weights; `05_portfolio`
both books' daily returns. For a formal review, `01_data` holds prices, opens, macro and the daily
risk-free rate; `03_scores` the runner's target weights; `04_eval` the rigor battery and cost
sensitivity; `05_portfolio` the vectorized book; `05b_native` the replay at design capital (the
review's primary stream) with the full `replay.json`; `06_verdict` the gates, kills and verdict.

The stages are receipts, not a second source of truth: the code is. They prove a replay reproduced the
recorded run, give fast access to any intermediate, and will be the inputs other research can fork from.

## The native replay (stage `05b_native`)

The fast engines answer "does it work"; the native event-driven engine answers "what would the
account have made": whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg
and the no-trade band, at the first-live capital ($50k).

* **Quick-screen PASS:** run automatically, before the adversarial review. Two books: the signal
  book as screened (a short ETF leg shows up as `short_weight_mean`; the account trades ETFs
  long-only) and the long-only book (long-flat or top third). Also in `signal_eval.json` →
  `native_replay`. Diagnostic: it never changes the verdict.
* **Conditional screen:** both books (ungated and gated), long-only. Diagnostic.
* **Formal review:** the replay at design capital *is* the primary stream (D7); the stage holds it.

The vectorized and native books are compared on monthly returns: the vectorized screen books
open-to-open returns two sessions after the decision, the native engine marks close to close.

## Commands

```bash
python -m alpha_research.research_pack build <spec>          # signal.yaml | condition.yaml | pool manifest.yaml [--run ID]
python -m alpha_research.research_pack build --all           # every recorded test
python -m alpha_research.research_pack check <spec>          # notebook = report = stages = ledger
python -m alpha_research.research_pack check --all
```

A new screen or conditional screen writes its stages itself; run `build` after it for the notebook
and report. A formal review is packed by `build` on its pool manifest: the run is replayed and must
reproduce the recorded data hashes, effective weights, primary returns, battery, replay and every
gate before anything is saved. Runs from before the native replay (September 2026) are listed as
`SKIP … legacy run`: today's pipeline cannot reproduce them, and re-running one is a new trial.
A spec that was never run (committed before its trial, or replaced before it got one) is listed by
`--all` as `SKIP … never run`. That needs the absence of every trace: no pack file beside the spec, no
run or dry-run folder and no ledger row under its id, in a ledger that can be read and is not empty.
With any trace, or any doubt, the spec is checked and a missing pack fails.

## Replay and backfill

The notebook calls the same functions the screen calls (`bundle_for`, `compute_scores`, `evaluate`,
`screen_checks`) and writes nothing: no ledger row, no trial. The BH-adjusted p is read from the saved
verdict, because it depends on the ledger's family as it stood when the run was recorded.

Screens recorded before WP-2.8 have no stages, so `build` backfills them: it replays the computation at
the recorded clock, requires the replayed scores to equal `scores.parquet` and the primary IC and t to
equal `signal_eval.json`, and only then saves the stages, marked `provenance: backfill-replay`. A replay
that does not match is refused (`BackfillMismatch`): the data or code moved since the run.

## Making a signal's construction visible

Inside a `signal_fn`, record the pieces worth seeing; outside a capture it is a no-op:

```python
from alpha_research.signals import trace

trace.record("carry", carry)        # a frame or series; copied when recorded
```

Where two signals run in one capture (a conditional screen's base book and conditioner), each
runs inside `trace.prefix(...)`, so the same library signal recorded twice cannot collide.

## The fingerprint

`id` is the first 16 hex digits of a hash over the spec hash, the research clock, the code commit, a digest
of the `01_data` stages and a digest of every stage. The report's first line, the clean notebook's
metadata and the stage manifest all carry it, and `check` also compares the verdict and primary IC with the
signal ledger.

**The thesis (DX16).** The thesis is outside the spec hash, so it has its own 12-digit digest. Every
`build` runs the thesis fail test (`failtest.md` / `failtest.json`) before it writes the report, and the
report's Thesis section and the fail test both carry the digest as `<!-- thesis: … -->`. `check` fails a
pack when that digest differs from the spec's current thesis, when the fail test is missing or belongs to
another run, or when the report does not link it. After you write or sharpen a thesis, run
`research_pack build <spec> --no-execute`. The pre-commit guard runs `check` whenever a `signal.yaml`,
`condition.yaml`, pool `manifest.yaml` or `failtest.*` with a pack beside it is staged. A spec that has not
run yet has no pack and is skipped.

## Working in a notebook (part 3)

Open the packs with the save hook on:

```bash
make lab        # JupyterLab with config/jupyter: every save of a pack notebook runs `research_pack sync`
```

Everything above the **Exploration** cell is the pre-registered replay; below it is yours.

| what you do | what happens |
|---|---|
| explore below the marker | stays in the notebook (and your executed copy) |
| tag a cell `report` (Property Inspector → Cell Tags) and save | its code and output (text, tables, figures) go into a labelled **Exploration addendum (post-hoc)** at the end of `report.md`; the verdict and every number above it never change |
| edit a replay cell | recorded in `pack_state.json` and reported; `check` (and the pre-commit guard) refuses to commit it. Numbers move only through `rerun` |
| commit | the pre-commit guard strips outputs from the notebook and checks notebook = report = stages; a pack whose stages are not on this machine is skipped |
| rebuild a pack (`build`) | the replay and report are regenerated; your exploration cells and the addendum are kept |

Without the hook: `python -m alpha_research.research_pack sync <notebook.ipynb>`.

## Replaying in the owner's reading clone: a table, not a stop (G255)

A replay notebook compares what today's code and data give with the stages saved at the run (`StageStore.check`). That
comparison stays **strict** everywhere a result is recorded: `research_pack build`, `rerun`, `check`, CI and the tests
raise `StageMismatch` on the first difference (`notebook.execute` sets `RESEARCH_PACK_ON_MISMATCH=raise` for the kernel it
starts, so a recorded replay is strict even in the reading clone).

In the owner's **reading clone** (the checkout `home/readclone.py` serves, `RESEARCH_READING_CLONE`) a difference no
longer stops the notebook. `check` shows one small Chinese table and the notebook goes on, so every later chart and
conclusion can be read:

| column | what it says |
|---|---|
| 哪一步 | the stage and name, for example `01_data/prices` |
| 当时保存的 / 今天算的 | rows × columns (or the first key that differs) of the saved and the new value |
| 不同的有多少 | rows (and columns) that differ; keys or numbers for a JSON stage |
| 最大差别 | the largest absolute difference, with its size relative to the saved value |
| 第一处不同 | the first date (frames) or key path (JSON) that differs |

Under the table: 原因, written only from what the comparison itself shows, and the sentence 记录在案的结论不变，下面用今天的数据继续.
The returned line starts with ⚠. The store remembers which steps already differed (and whether `store.unmoved` found every
data fingerprint as saved), so the 原因 is one of:

- a **data step** (`01_data`): every extra date is later than the saved last day → 后来多了新数据; dates that do not
  line up in the middle → 日期对不上: the availability rule or the source changed (not checked which); the same day with
  another value (or a value on one side only, which the line says) → the source revised it, or our date-alignment rule changed (not checked which);
- a **later step** after one that already differed → 上面的 <that step> 已经不同，这里跟着变（有没有别的原因没查）; after steps that all matched
  and fingerprints that matched → 输入数据和当时完全一样，所以是代码（或程序库版本）后来变了; after steps that matched without a
  fingerprint → the difference comes from what this step reads itself or from the code (not checked which);
- a JSON stage with new keys and moved numbers says both; new keys alone say 代码多了参数或字段.

The recorded numbers, the verdicts and the ledger are not touched.

Which mode: `RESEARCH_PACK_ON_MISMATCH` decides when set and not empty (`show`; any other value means `raise`). Without
it the checkout this code runs from decides: the reading clone is `show`, every other checkout is `raise`. Running
inside IPython decides nothing (the strict replay runs there too).

Date units: before comparing, a frame's datetime index and datetime columns are read in nanoseconds, so a file stored
as `datetime64[ns]` and a pandas 3 frame in `[us]` are the same days (strict mode too). A value that differs still
counts.

Two other places that stopped a reading replay use the same switch: `store.unmoved(moved, n)` (the data-lineage cell of a
pool replay, was `assert not moved`) and `stages.agree(what, ok, detail)` (the last cell of an EDA notebook that
compares its saved files with the recomputation, `2026-12-13_eda_stress_gate`). A signal or condition replay's final
`assert verdict == recorded_verdict` is **not** softened: a card whose verdict flips under today's data is for the lead
to read, not for the page to hide.

## A screen whose numbers stay off the public repo (`WITHHELD.md`, G262)

Some data may not be passed on: the repo is public, and a number computed from exchange settles (CME) is not committed
until the terms are on file. Put a file `WITHHELD.md` in the spec folder **before the run**, three lines: why, where the
pack is, who can open it. Then `research_pack build` and the fail test write the notebook, report, figures and fail test
under `data/signal_runs/<signal_id>/<spec hash>/pack/` (not in git); `research_pack check` reads them there and fails if
a pack file stands in the spec folder; the card's `*screen:*` line names the failed gates and no number; `RESEARCH_INDEX.md`
shows the verdict and "numbers kept on the owner's computer (exchange terms)"; the home page links the study's `eda.md`.
`research_pack rerun` refuses such a folder, and a condition test with the marker is not supported (refused). What this
does **not** cover: anything written by hand (spec header, card text, tracker, findings, PR text). Read the diff.

## Re-runs: when the numbers move

```bash
python -m alpha_research.research_pack rerun <signal.yaml | condition.yaml>
python -m alpha_research.research_pack signoff <spec> --version N --by owner
```

`rerun` replays the test with today's code and data. If every stage reproduces, it says so and
writes nothing. If anything moved (a bug fix, code or data drift), the record stays as it is and the
re-run gets its own stages (`stages_vN`) and `report.vN.md` with the moved numbers. If the
**verdict flips**, the re-run is a trial of its own in the signal ledger (`<hash>:rerunN`, verdict
`HELD:<new>`, so the family's BH count grows) and is **held for the owner's sign-off**: `check` shows
it as a NOTE, and no adversarial or formal review starts until `signoff`. A formal review is re-run
as a new review (`python -m alpha_research.review run`), which is already a trial.

`rerun` takes one test and may write a report version and a ledger row. To see every recorded test again without
recording anything (recorded, again under its own rules, and under today's rules), use `rerun-all`: see
`strategy_pool_workflow.md`, "Every recorded test once more".

```bash
python -m alpha_research.research_pack rerun-all [--only ID ...] [--out DIR] [--workers N]
```

## Forking a related problem

```bash
python -m alpha_research.ideas fork IDEA-049 \
    --from alpha_research/research/signals/duration_carry_ts_idea049/signal.yaml \
    --stage 02_features/carry --slug <slug> --statement "..." --sketch "..." --scores 3 3 4
```

The fork is a new IDEAS card (status `unvalidated`) linked both ways to its parent, with a
`*derived:*` line naming the test, the stage and the run fingerprint, flagged **derived after
results**. It keeps the parent's family (a screen of it enters the same BH pass) and its evidence
tier is `novel` at most; a spec screened from it carries `derived_from`, which enforces both.
`alpha_research/research/forks/<idea>_<slug>/` holds `fork.json` (the lineage) and a starter
notebook that loads the parent's stage. The IDEAS integrity check runs before the card is kept.
