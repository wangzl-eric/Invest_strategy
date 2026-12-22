# Earnings and expectations watch (DATA-5)

Plan: `docs/plans/2026-12-19_earnings_expectations_watch_plan.md` (owner decision DX153). What each source gives:
`docs/data/history/2026-12-20_earnings_watch_source_test.md`. Built so far: the daily consensus snapshot (P1).

**Why daily:** free sources give today's consensus only. A day without a snapshot cannot be recovered later.

## Commands

```bash
python -m alpha_research.quant_data.pipelines.ingest_earnings_estimates      # store today's snapshot (no model call)
python -m alpha_research.quant_data.verify_earnings_estimates [--day D]      # check a stored day, default the latest
bash scripts/run_earnings_watch.sh                                           # both, as the scheduled job runs them
bash scripts/setup_earnings_watch.sh [update|remove]                         # the schedule, and the checkout it runs from
bash scripts/setup_events_news.sh [update|remove]                            # the second job of that checkout (G221, below)
python -m alpha_research.quant_data.tracker fold                             # job events from the spool into the ledger
```

To add a company, add one line to `config/universe/earnings_watch.yaml`. Its history starts that day.

## The dataset

`yfinance/estimates/earnings_watch/1d`, one row per company, period and field. Yahoo data: personal research only, and
never committed.

| Column | Meaning |
|---|---|
| `as_of` | UTC date of the snapshot. The day turns at 08:00 in Singapore, so at the job's 08:30 it equals the local date |
| `fetched_at` | when this company's answer arrived; the point-in-time availability of the row |
| `ticker`, `period`, `period_end` | `0q`, `+1q`, `0y`, `+1y` and the day that period ends |
| `field`, `value`, `currency` | 36 fields: `revenue_*`, `eps_gaap_*`, `eps_norm_*`. An empty field keeps its row, null |
| `default_basis` | the EPS basis Yahoo shows as its headline for this company that day, `gaap` or `norm` |

Reading it safely:

- **Match by `period_end`, not by `period`.** Yahoo moves the labels days or weeks after a report.
- **Pick one EPS basis and stay on it.** Yahoo's headline mixes them across companies, and sometimes within one.
- **Check the analyst count.** An average with 0 or 1 analysts is not a consensus.
- Signed off WARN by the owner on 2026-12-22 (ledger row; `SIGNOFF_LIMITS.yaml` SL-011). History starts 2026-12-19.

## Rules the job keeps

- Append-only: a run writes new files and changes none. A rerun the same day fetches only companies without rows.
- A failure is retried the same UTC day (after 30 s, 2 min, 10 min). What is still missing is a line in
  `_gaps.jsonl`, and so is a day without any run. Gaps are never filled.
- Every answer is kept as received in the raw layer, also when it cannot be parsed.
- Each run that asks for data records an ingest event, and each check a verify event, in the data ledger. The job
  exits 1 if a company is missing or a check fails.

## Where the daily job runs

launchd runs `scripts/run_earnings_watch.sh` at 08:30 local time, from a clone used by jobs only:
`~/PA Investment/Invest_strategy_jobs`. If the Mac is asleep at 08:30, the run starts at the next wake. A second run
on the same UTC day fetches nothing it already has.

**Not installed yet (2026-12-20):** it is installed after the pull request merges. Until then a day needs a run by hand.

| Place | Why not |
|---|---|
| The main checkout | It holds the owner's uncommitted files and sat about 1,100 commits behind `main`, so a job there runs old code |
| A session worktree | It is deleted after the merge |
| A locked worktree | It would work, but a worktree clean-up can remove it |
| **A separate clone** (chosen) | It stays, it is never worked in, and it can always fast-forward |

### Set up, update, remove

Run these from any checkout, except where a path is given.

1. `bash scripts/setup_earnings_watch.sh` creates the clone if it is missing. It then stops and prints the next command,
   because it refuses to install from any checkout but the clone.
2. `bash "$HOME/PA Investment/Invest_strategy_jobs/scripts/setup_earnings_watch.sh"` installs the schedule.
3. `bash scripts/setup_earnings_watch.sh update` fetches and fast-forwards the clone (`merge --ff-only`). **Run it by hand
   after each merge that touches the job, and after each fold.** The job does not update itself: a broken `main` would
   cost a day that cannot be recovered. If the schedule itself changed, the command says to install again.
4. `bash scripts/setup_earnings_watch.sh remove` uninstalls the schedule. The clone and the data stay.

Installing and updating both stop if the clone is not on `main`, has an edited tracked file, or has a commit of its own.
Each run prints the commit it ran from in `logs/earnings_watch.log` in the clone.

### What the job reads and writes

`<lake>` is `data_lake/` in the main checkout, where every other pipeline writes too. Git ignores it.

| | Path |
|---|---|
| Reads | the clone: code, `config/universe/earnings_watch.yaml`, `docs/data/ledger.jsonl` |
| Reads | `<lake>`: the stored days of this dataset, and its own spool |
| Writes | `<lake>/raw/yfinance/estimates/earnings_watch/1d/`: the answers as received |
| Writes | `<lake>/clean/yfinance/estimates/earnings_watch/1d/`: the rows, `_manifests/`, `_reports/<day>/`, `_gaps.jsonl`, `.lock` |
| Writes | `<lake>/_tracker_spool/earnings_watch.jsonl`: its ledger events |
| Writes | the clone's `logs/earnings_watch.log` (ignored by git) and `~/Library/Caches/py-yfinance/` (Yahoo's cookie) |

It does not read `.env`: Yahoo needs no key. It writes no tracked file, in the main checkout or in the clone. Checked on
2026-12-20 with two full runs in a made-up home folder: those were the only files written, both checkouts stayed clean,
and the second run added no data file.

### Ledger events: spool, then fold

The data ledger is a tracked file. If the job wrote to it, the clone could no longer fast-forward. So in the clone the
runner sets `DATA_TRACKER_SPOOL`, and the tracker appends the job's ingest and verify events to that file instead.

About once a week, in a work branch:

1. `python -m alpha_research.quant_data.tracker fold` copies every event that is not in the ledger yet, and renders
   `DATA_TRACKER.md`. It never changes the spool, and a second fold adds nothing.
2. Commit both files and merge the pull request.
3. `bash scripts/setup_earnings_watch.sh update`. The job compares the spool with the clone's own ledger, so the
   clone needs the merged one.

The daily check warns (`ledger_spool`) when an event has waited more than 7 days.

A run anywhere else (a work branch, by hand) does not set the variable and writes to that checkout's ledger as usual.

## The second job in this checkout: events + news (G221), and a third thing: the home page (G223)

Since G221 (2026-12-21, owner "补进并挪走") the jobs clone runs two daily jobs. The events + news job
(`com.pa-investment.events-news`, 08:15 local: `ingest_events`, then `archive_news --catch-up 7`) used to run from the
main checkout, and every run appended its ingest events to that checkout's `docs/data/ledger.jsonl`, which nobody
committed: 80 events from 2026-11-18 to 2026-12-21 sat there until G221 put them into `main`.

| | Earnings watch | Events + news |
|---|---|---|
| Runner | `scripts/run_earnings_watch.sh` | `scripts/run_events_news.sh` |
| Installer | `scripts/setup_earnings_watch.sh` | `scripts/setup_events_news.sh` |
| Time | 08:30 local | 08:15 local |
| Spool | `<lake>/_tracker_spool/earnings_watch.jsonl` | `<lake>/_tracker_spool/events_news.jsonl` |
| Log | `logs/earnings_watch.log` in the clone | `logs/events_news.log` in the clone |

Both installers use the same pieces (`scripts/jobs_checkout.sh`: the clean check, the fast-forward, the plist, the
"create the clone and stop" rule). Both follow the rules above: install only from the clone, `update` by hand after a
merge that touches a job (either `update` command fast-forwards the one clone; each says if its own schedule changed),
`remove` keeps the clone and the data. The weekly `tracker fold` takes every file in the spool folder, so both jobs'
events come in with one command. A run of `run_events_news.sh` anywhere else (a work branch, by hand) writes to that
checkout's ledger as usual.

```bash
bash scripts/setup_events_news.sh [update|remove]     # or install, from "$HOME/PA Investment/Invest_strategy_jobs"
```

**G223: the research home page server is the third agent of this clone.** `com.pa-investment.research-home` is not a
daily job: it is always on (`RunAtLoad`, `KeepAlive`), runs `scripts/run_research_home.sh` and writes no ledger event, so
it has no spool to fold. Installer: `scripts/setup_research_home.sh [update|remove]`, the same shape as the two above. A fourth agent, JupyterLab on :8888 for the EDA walkthrough notebooks (G232), runs from the same clone but serves a separate reading clone (`~/PA Investment/Invest_strategy_read`); installer `scripts/setup_research_lab.sh [update|remove]`; see `research_home_page.md`.
Its `update` fast-forwards the one clone too, and tells you to restart the server (`launchctl kickstart -k
gui/$(id -u)/com.pa-investment.research-home`). Guide: `docs/guides/research_home_page.md`.
