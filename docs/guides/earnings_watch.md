# Earnings and expectations watch (DATA-5)

Plan: `docs/plans/2026-12-19_earnings_expectations_watch_plan.md` (owner decision DX153). What each source gives:
`docs/data/history/2026-12-20_earnings_watch_source_test.md`. Built so far: the daily consensus snapshot (P1).

**Why daily:** free sources give today's consensus only. A day without a snapshot cannot be recovered later.

## Commands

```bash
python -m alpha_research.quant_data.pipelines.ingest_earnings_estimates      # store today's snapshot (no model call)
python -m alpha_research.quant_data.verify_earnings_estimates [--day D]      # check a stored day, default the latest
bash scripts/run_earnings_watch.sh                                           # both, as the scheduled job runs them
```

To add a company, add one line to `config/universe/earnings_watch.yaml`. Its history starts that day.

## The dataset

`yfinance/estimates/earnings_watch/1d`, one row per company, period and field. Yahoo data: personal research only, and
never committed.

| Column | Meaning |
|---|---|
| `as_of` | UTC date of the snapshot. 08:00 in Singapore is 00:00 UTC, so it equals the local date of the job's run |
| `fetched_at` | when this company's answer arrived; the point-in-time availability of the row |
| `ticker`, `period`, `period_end` | `0q`, `+1q`, `0y`, `+1y` and the day that period ends |
| `field`, `value`, `currency` | 36 fields: `revenue_*`, `eps_gaap_*`, `eps_norm_*`. An empty field keeps its row, null |
| `default_basis` | the EPS basis Yahoo shows as its headline for this company that day, `gaap` or `norm` |

Reading it safely:

- **Match by `period_end`, not by `period`.** Yahoo moves the labels days or weeks after a report.
- **Pick one EPS basis and stay on it.** Yahoo's headline mixes them across companies, and sometimes within one.
- **Check the analyst count.** An average with 0 or 1 analysts is not a consensus.
- No research use before a validation report and the owner's sign-off.

## Rules the job keeps

- Append-only: a run writes new files and changes none. A rerun the same day fetches only companies without rows.
- A failure is retried the same UTC day (after 30 s, 2 min, 10 min). What is still missing is a line in
  `_gaps.jsonl`, and so is a day without any run. Gaps are never filled.
- Every answer is kept as received in the raw layer, also when it cannot be parsed.
- Each run that asks for data records an ingest event, and each check a verify event, in the data ledger. The job
  exits 1 if a company is missing or a check fails.

## Scheduling

`scripts/setup_earnings_watch.sh` installs a launchd agent for 08:00 local time, and launchd catches up at the next
wake. **Not installed yet:** where it runs from waits for the research lead. It cannot run from a worktree (the script
refuses), and a checkout that the job writes ledger events into cannot fast-forward, because the ledger is a tracked
file.
