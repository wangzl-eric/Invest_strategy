# Research pack: a replayable notebook and a report for every test

*WP-2.8, owner decision DX14 (2026-11-07). This first part covers quick screens. Conditional gates and
formal reviews follow, then the notebook-save trigger and the `fork` command.*

Every test leaves two synced views of one run:

| | where | what |
|---|---|---|
| **Saved stages** | `data/signal_runs/<signal_id>/<spec_hash>/stages/` (git-ignored) | the output of each pipeline step, with a manifest of content hashes and the run **fingerprint** |
| **Notebook** | `alpha_research/research/signals/<id>/notebook.ipynb` (clean, committed); executed copy + HTML beside the run | a replay: imports the production code and re-runs the pipeline step by step, asserting each step equals its saved stage |
| **Report** | `alpha_research/research/signals/<id>/report.md` + `report_assets/` | spec, verdict and its three conditions, primary result, baselines, stability, books, signal construction |

## The stages

| stage | holds |
|---|---|
| `01_data` | every bundle frame the signal saw (lake data, point in time, cut at the research clock) |
| `02_features` | the intermediates the signal records with `trace.record` (e.g. carry and roll-down) |
| `03_scores` | the signal's scores |
| `04_eval` | labels (`fwd_excess_primary`), the daily IC series, baseline ICs, residual scores, the whole battery (`battery.json`) |
| `05_portfolio` | the books: signal, equal-weight, long-flat or top-k, each baseline |
| `06_verdict` | verdict, the three checks, the BH-adjusted p as the ledger gave it at run time |

The stages are receipts, not a second source of truth: the code is. They prove a replay reproduced the
recorded run, give fast access to any intermediate, and will be the inputs other research can fork from.

## Commands

```bash
python -m alpha_research.research_pack build <signal.yaml>   # stages (backfilled if missing) + notebook + report
python -m alpha_research.research_pack build --all           # every recorded screen
python -m alpha_research.research_pack check <signal.yaml>   # notebook = report = stages = ledger
python -m alpha_research.research_pack check --all
```

A new screen (`python -m alpha_research.signals screen …`) writes its stages itself; run `build` after it
for the notebook and report.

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

## The fingerprint

`id` is the first 16 hex digits of a hash over the spec hash, the research clock, the code commit, a digest
of the `01_data` stages and a digest of every stage. The report's first line, the clean notebook's
metadata and the stage manifest all carry it, and `check` also compares the verdict and primary IC with the
signal ledger.
