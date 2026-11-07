# Research pack: a replayable notebook and a report for every test

*WP-2.8, owner decision DX14 (2026-11-07). Part 1 covered quick screens; part 2 adds conditional
screens, formal reviews and the native replay. Part 3 brings the notebook-save trigger, the `fork`
command and the autopilot wiring.*

Every test leaves two synced views of one run:

| | where | what |
|---|---|---|
| **Saved stages** | `data/signal_runs/<signal_id>/<spec_hash>/stages/` (git-ignored) | the output of each pipeline step, with a manifest of content hashes and the run **fingerprint** |
| **Notebook** | next to the spec (clean, committed); executed copy + HTML beside the run | a replay: imports the production code and re-runs the pipeline step by step, asserting each step equals its saved stage |
| **Report** | `report.md` + `report_assets/` next to the spec | spec, verdict and its conditions, primary result, books, charts, the native replay |

Where each test's pack lives:

| test | spec | pack folder | stages |
|---|---|---|---|
| quick screen | `research/signals/<id>/signal.yaml` | same folder | `data/signal_runs/<id>/<hash>/stages/` |
| conditional screen | `research/conditions/<id>/condition.yaml` | same folder | `data/signal_runs/<id>/<hash>/stages/` |
| formal review | `research/pool/<id>/manifest.yaml` | `research/pool/<id>/runs/<run_id>/` (+ the run's `manifest_snapshot.yaml`) | `data/backtest_runs/<run_id>/stages/` |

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
