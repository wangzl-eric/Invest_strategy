# The saved files of the two recorded PASS runs are back (2026-12-13, goal G4)

## Conclusion

The only two recorded PASS results have their own saved files again. A dry run of 2026-11-30 had written over them
(PP-029). Both research packs now pass `research_pack check`. No trial was run, and no report, verdict, ledger row or
number in the repo changed. Nothing was deleted: the dry run's 66 files are kept under `data/signal_runs/_dry/`.

| run | fingerprint before | fingerprint now | printed in the committed report |
|---|---|---|---|
| `duration_carry_ts_idea049` (IDEA-049) | 5bfa52d36ef8e38e | 53bb2411947da812 | 53bb2411947da812 |
| `cond_trend_gate_equity_rp` (IDEA-037) | 22895d08d5f51ea8 | b79089dc67b51f18 | b79089dc67b51f18 |

A fingerprint is a short code computed from the spec, the research clock, the code commit, the data and the content of
every saved step. If any saved table changes by one digit, the code changes.

## When each set of files was made

| what | kind | made on | data to |
|---|---|---|---|
| the two results | recorded runs | 2026-10-28 and 2026-10-24 | 2025-04-28 and 2025-04-24 |
| the files that were in the folders | dry run, records nothing | 2026-11-30 | 2025-09-30 |
| the files there now | re-created at the recorded clock, not a trial | 2026-12-13 | 2025-04-28 and 2025-04-24 |

## What the two tests are

- **Duration carry** holds five Treasury ETFs (SHY, IEI, IEF, TLT, ZROZ) in proportion to carry plus roll-down per
  year of duration. The intuition: when the curve is steep, a holder of long bonds is paid more for bearing rate risk.
- **The trend gate** holds five equity ETFs (SPY, EFA, EEM, EWJ, IWM) at equal risk, multiplies each by its own trend
  score between 0 and 1, and parks the rest in T-bills. The intuition: slow bear markets last for months, so a book
  that steps out once the trend turns loses less in the worst months.

## How the files were re-created, and what the match proves

- **Code and data.** Commit c2f29344, the code the packs were built with, in the Python 3.10 environment of that time.
  The data stop at the recorded clock.
- **Against the ledger.** The main numbers had to equal the ledger row to the last digit before anything was written:
  IC 0.22306574, t 2.637, p 0.0042 for duration carry; 0.70% a month, t 2.532, p 0.0090 for the gate.
- **Against the report.** The fingerprint of the new files had to equal the one printed in the committed report.
- **The commit label is copied, not re-earned.** The recorded packs were built from commit a71e5197 with uncommitted
  changes, which c2f29344 then committed. That label is written as it was, so the match proves the spec, the clock, the
  data and every saved step, not the label.
- **Five files have no original to compare with.** `verdict.md` (both runs), `signal_eval.json`, `condition_eval.json`
  and `spec.json` lie outside the fingerprint, and nobody saved a checksum of the originals. They are written from the
  same replay and the ledger row, and their main numbers equal the ledger. `scores.parquet` also lies outside, and
  equals the saved step `03_scores`.
- The new manifests and JSON files carry a `restored` note with the date and the reason.

## Checks

| check | before | after |
|---|---|---|
| `research_pack check` on the two specs | both fail | both OK |
| `research_pack check --all` on main | 27 OK, 9 failed, 5 skipped (at 9e4e8c29) | 29 OK, 7 failed, 5 skipped (at 766296cd) |
| a plain `research_pack index` | relabels both results PROVISIONAL | both stay PASS; the file equals the one in PR 299 |
| files of the old state that can no longer be found | | 0 |
| the other 1,017 files under `data/signal_runs/` | | all unchanged |

The seven that still fail have other causes: four review notebooks wait for PR 299, and three specs were never run.

**`research_pack index` and `make research` are safe to run again.** The warning in the G128 tracker entry is lifted.

## The checksum of every file

[`files.csv`](2026-12-13_two_pass_runs_restored/files.csv) lists all 77 files of the two folders with their SHA-256
before and after: 66 replaced, 3 that only the recorded run had, and 8 that were not touched. The replaced files are now
in `data/signal_runs/_dry/<run>/<spec hash>-dryrun-20261130/`.

To compare the folders with the list, from the root of a checkout on the machine that holds the runs:

```bash
PYTHONPATH=. python docs/data/history/2026-12-13_two_pass_runs_restored/verify.py
```

## What had read the wrong files

The two versions agree on every shared day. The dry run only adds the five months to 2025-09-30. Two pages had read them:

- The two-scales page (PR 278 and PR 292), which says which version it read.
- The one-standard proposal (PR 289), which does not. On the recorded files its alpha t reads 1.51 instead of 1.55 for
  duration carry, and 0.43 instead of 0.55 for the trend gate. No reading changes.

Both pages are rebuilt on the recorded files in their own PRs.
