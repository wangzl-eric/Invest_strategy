"""Weekly scoreboard of the research lead (UP-24; the DX44 metric).

Per DX23 trial week (Monday 00:00 SGT to the next Monday) it counts:

* trials: specs whose first signal-ledger row falls in the week. A re-run of a spec that was
  already screened is not a new trial, because a trial's identity is its spec hash. A
  research-pack re-run (ledger hash ``<hash>:rerunN``, verdict ``HELD:...``) is skipped too:
  it is not a new trial (DX23), and its held verdict waits for the owner's sign-off;
* passes: trials whose latest verdict is PASS.

The powered trials and expected passes of DX44 went with the computed pass chance (DX165).

It only reads the ``signal_ledger`` table and the spec files. Formal reviews, gate passes and
the book-vs-60/40 gap (DX26) are not counted here. The lead reports them from the pool and the
latest book run.

    python -m alpha_research.lead scoreboard [--weeks 6] [--json]
"""

from __future__ import annotations

import dataclasses
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from alpha_research.audit.checks import LedgerRow, SpecFile
from alpha_research.lead.plan import SGT, utc, week_start

RERUN_MARK = ":rerun"  # research-pack re-runs (alpha_research/research_pack/rerun.py)


def is_rerun(spec_hash: str) -> bool:
    return RERUN_MARK in spec_hash


@dataclasses.dataclass(frozen=True)
class Trial:
    signal_id: str
    spec_hash: str
    kind: str  # "signal" | "condition" | "unknown"
    first_at: datetime  # UTC, the spec hash's first ledger row
    verdict: str  # the latest row's verdict

    @property
    def week(self) -> date:
        return week_start(self.first_at)

    @property
    def passed(self) -> bool:
        return self.verdict.strip().upper() == "PASS"


def _first_and_latest(
    rows: Sequence[LedgerRow],
) -> Tuple[Dict[str, LedgerRow], Dict[str, LedgerRow]]:
    """Each trial's first and latest ledger row; re-run rows are not trials."""
    first: Dict[str, LedgerRow] = {}
    latest: Dict[str, LedgerRow] = {}
    for row in rows:
        if row.created_at is None or is_rerun(row.spec_hash):
            continue
        at = utc(row.created_at)
        if row.spec_hash not in first or at < utc(first[row.spec_hash].created_at):
            first[row.spec_hash] = row
        if row.spec_hash not in latest or at >= utc(latest[row.spec_hash].created_at):
            latest[row.spec_hash] = row
    return first, latest


def build_trials(rows: Sequence[LedgerRow], specs: Sequence[SpecFile]) -> List[Trial]:
    """One trial per spec hash."""
    first, latest = _first_and_latest(rows)
    kind_by_hash: Dict[str, str] = {}
    kind_by_id: Dict[str, str] = {}
    for s in specs:
        kind_by_hash.setdefault(s.spec_hash, s.kind)
        kind_by_id.setdefault(s.spec_id, s.kind)
    trials = []
    for spec_hash, row in first.items():
        trials.append(
            Trial(
                signal_id=row.signal_id,
                spec_hash=spec_hash,
                kind=kind_by_hash.get(spec_hash)
                or kind_by_id.get(row.signal_id)
                or "unknown",
                first_at=utc(row.created_at),
                verdict=latest[spec_hash].verdict or "",
            )
        )
    return trials


def trials_in_week(rows: Sequence[LedgerRow], monday: date) -> int:
    """Spec hashes whose first ledger row falls in the week (the DX23 trial count)."""
    first, _ = _first_and_latest(rows)
    return sum(week_start(row.created_at) == monday for row in first.values())


def recent_weeks(now: datetime, n: int) -> List[date]:
    this = week_start(now)
    return [this - timedelta(days=7 * k) for k in range(max(n, 1) - 1, -1, -1)]


def summarize(trials: Sequence[Trial], weeks: Sequence[date]) -> List[Dict]:
    out = []
    for monday in weeks:
        wk = [t for t in trials if t.week == monday]
        out.append(
            {
                "week_start": monday.isoformat(),
                "trials": len(wk),
                "quick": sum(t.kind == "signal" for t in wk),
                "conditional": sum(t.kind == "condition" for t in wk),
                "passes": sum(t.passed for t in wk),
            }
        )
    return out


def render(
    summaries: Sequence[Dict],
    trials: Sequence[Trial],
    now: datetime,
    detail_weeks: int = 2,
) -> str:
    this = week_start(now).isoformat()
    lines = [
        f"Research lead scoreboard (UP-24, DX44), {utc(now).astimezone(SGT):%Y-%m-%d %H:%M} SGT",
        "",
        "| Week (Mon, SGT) | Trials | Passes |",
        "|---|---|---|",
    ]
    for s in summaries:
        label = s["week_start"] + (" (to date)" if s["week_start"] == this else "")
        lines.append(f"| {label} | {s['trials']} | {s['passes']} |")
    shown = {s["week_start"] for s in summaries[-detail_weeks:]}
    detail = [t for t in trials if t.week.isoformat() in shown]
    if detail:
        lines += ["", "Trials in the last weeks shown:"]
        for t in sorted(detail, key=lambda t: t.first_at):
            lines.append(
                f"- {t.first_at.date()} {t.signal_id} [{t.kind}] {t.verdict or '?'}"
            )
    return "\n".join(lines)


def scoreboard(
    weeks: int = 6, now: Optional[datetime] = None
) -> Tuple[Optional[Dict], str]:
    """(report, reason). The report is None when the ledger cannot be read."""
    from alpha_research.audit import sources

    now = utc(now or datetime.now(timezone.utc))
    rows, why = sources.read_ledger()
    if rows is None:
        return None, why
    specs, errors = sources.read_specs()
    trials = build_trials(rows, specs)
    summaries = summarize(trials, recent_weeks(now, weeks))
    return {
        "generated_at": now.isoformat(),
        "weeks": summaries,
        "trials": [
            dict(dataclasses.asdict(t), first_at=t.first_at.isoformat())
            for t in trials
            if t.week.isoformat() in {s["week_start"] for s in summaries}
        ],
        "spec_load_errors": errors,
        "markdown": render(summaries, trials, now),
    }, ""
