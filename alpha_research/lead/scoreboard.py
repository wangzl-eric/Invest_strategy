"""Weekly scoreboard of the research lead (UP-24; the DX44 metric).

Per DX23 trial week (Monday 00:00 SGT to the next Monday) it counts:

* trials: specs whose first signal-ledger row falls in the week. A re-run of a spec that was
  already screened is not a new trial, because a trial's identity is its spec hash;
* powered: trials with a prior written for that spec hash, committed before the trial ran,
  whose pass probability is at least 20% (DX44);
* passes: trials whose latest verdict is PASS;
* expected passes: the sum of the registered pass probabilities. The lead compares it with
  the passes every quarter.

A trial counts as not powered, with the reason, when it has no prior, a prior written for
another spec hash, a prior committed only after the trial, or a prior never committed.

It only reads: the ``signal_ledger`` table, the spec files, and the git history of each
``prior.json``. Formal reviews, gate passes and the book-vs-60/40 gap (DX26) are not
counted here. The lead reports them from the pool and the latest book run.

    python -m alpha_research.lead scoreboard [--weeks 6] [--json]
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from alpha_research.audit.checks import LedgerRow, SpecFile
from alpha_research.lead.plan import POWERED_MIN, SGT, utc, week_start
from alpha_research.lead.prior import PRIOR_FILE, PriorError, parse_prior

REGISTERED = "registered"

# One committed version of a prior.json: (its parsed JSON or None, the commit time).
Version = Tuple[Optional[dict], datetime]
# spec folder (repo-relative) -> (committed versions newest first, file on disk now)
PriorReader = Callable[[str], Tuple[List[Version], bool]]


@dataclasses.dataclass(frozen=True)
class Trial:
    signal_id: str
    spec_hash: str
    kind: str  # "signal" | "condition" | "unknown"
    first_at: datetime  # UTC, the spec hash's first ledger row
    verdict: str  # the latest row's verdict
    pass_probability: Optional[float]  # from the registered prior only
    prior_source: str  # "up8_table" | "manual" | ""
    prior_status: str  # REGISTERED, or why the trial is not counted as powered

    @property
    def week(self) -> date:
        return week_start(self.first_at)

    @property
    def registered(self) -> bool:
        return self.prior_status == REGISTERED

    @property
    def powered(self) -> bool:
        return (
            self.registered
            and self.pass_probability is not None
            and self.pass_probability >= POWERED_MIN
        )

    @property
    def passed(self) -> bool:
        return self.verdict.strip().upper() == "PASS"


def git_prior_reader(root: Path) -> PriorReader:
    """Read every committed version of ``<spec folder>/prior.json`` on the checked-out branch."""

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)

    def read(spec_dir: str) -> Tuple[List[Version], bool]:
        rel = f"{spec_dir}/{PRIOR_FILE}"
        on_disk = (root / rel).exists()
        log = git("log", "--format=%H %cI", "--", rel)
        versions: List[Version] = []
        if log.returncode != 0:
            return versions, on_disk
        for line in log.stdout.splitlines():
            if not line.strip():
                continue
            commit, when = line.split(maxsplit=1)
            committed_at = utc(datetime.fromisoformat(when.strip()))
            shown = git("show", f"{commit}:{rel}")
            if shown.returncode != 0:  # the commit deleted the file
                continue
            try:
                versions.append((json.loads(shown.stdout), committed_at))
            except json.JSONDecodeError:
                versions.append((None, committed_at))
        return versions, on_disk

    return read


def _judge(
    versions: List[Version], on_disk: bool, spec_hash: str, trial_at: datetime
) -> Tuple[Optional[float], str, str]:
    """(pass probability, source, status) of the newest valid prior committed before the trial."""
    if not versions:
        return None, "", "prior not committed" if on_disk else "no prior"
    late = False
    for raw, committed_at in versions:  # newest first
        try:
            prior = parse_prior(raw)
        except PriorError:
            continue
        if prior.spec_hash != spec_hash:
            continue
        if committed_at > trial_at:
            late = True
            continue
        return prior.pass_probability, prior.source, REGISTERED
    if late:
        return None, "", "prior committed after the trial"
    return None, "", "no valid prior for this spec hash"


def build_trials(
    rows: Sequence[LedgerRow], specs: Sequence[SpecFile], read_prior: PriorReader
) -> List[Trial]:
    """One trial per spec hash (rows oldest first), judged against its committed priors."""
    first: Dict[str, LedgerRow] = {}
    latest: Dict[str, LedgerRow] = {}
    for row in rows:
        if row.created_at is None:
            continue
        first.setdefault(row.spec_hash, row)
        latest[row.spec_hash] = row
    where = {s.spec_id: (str(PurePosixPath(s.path).parent), s.kind) for s in specs}
    trials = []
    for spec_hash, row in first.items():
        trial_at = utc(row.created_at)
        spec_dir, kind = where.get(row.signal_id, ("", "unknown"))
        if spec_dir:
            versions, on_disk = read_prior(spec_dir)
            prob, source, status = _judge(versions, on_disk, spec_hash, trial_at)
        else:
            prob, source, status = None, "", "no spec file with this id"
        trials.append(
            Trial(
                signal_id=row.signal_id,
                spec_hash=spec_hash,
                kind=kind,
                first_at=trial_at,
                verdict=latest[spec_hash].verdict or "",
                pass_probability=prob,
                prior_source=source,
                prior_status=status,
            )
        )
    return trials


def trials_in_week(rows: Sequence[LedgerRow], monday: date) -> int:
    """Spec hashes whose first ledger row falls in the week (the DX23 trial count)."""
    seen, count = set(), 0
    for row in rows:
        if row.created_at is None or row.spec_hash in seen:
            continue
        seen.add(row.spec_hash)
        count += week_start(row.created_at) == monday
    return count


def recent_weeks(now: datetime, n: int) -> List[date]:
    this = week_start(now)
    return [this - timedelta(days=7 * k) for k in range(max(n, 1) - 1, -1, -1)]


def summarize(trials: Sequence[Trial], weeks: Sequence[date]) -> List[Dict]:
    out = []
    for monday in weeks:
        wk = [t for t in trials if t.week == monday]
        reg = [t for t in wk if t.registered]
        out.append(
            {
                "week_start": monday.isoformat(),
                "trials": len(wk),
                "quick": sum(t.kind == "signal" for t in wk),
                "conditional": sum(t.kind == "condition" for t in wk),
                "powered": sum(t.powered for t in wk),
                "with_prior": len(reg),
                "expected_passes": round(
                    sum(t.pass_probability or 0.0 for t in reg), 2
                ),
                "passes": sum(t.passed for t in wk),
                "passes_with_prior": sum(t.passed for t in reg),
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
        f"Powered = a prior committed before the trial with pass probability >= {POWERED_MIN:.0%}.",
        "",
        "| Week (Mon, SGT) | Trials | Powered | With prior | Expected passes | Passes |",
        "|---|---|---|---|---|---|",
    ]
    for s in summaries:
        label = s["week_start"] + (" (to date)" if s["week_start"] == this else "")
        lines.append(
            f"| {label} | {s['trials']} | {s['powered']} | {s['with_prior']} | "
            f"{s['expected_passes']:.2f} | {s['passes']} |"
        )
    shown = {s["week_start"] for s in summaries[-detail_weeks:]}
    detail = [t for t in trials if t.week.isoformat() in shown]
    if detail:
        lines += ["", "Trials in the last weeks shown:"]
        for t in sorted(detail, key=lambda t: t.first_at):
            prob = (
                ""
                if t.pass_probability is None
                else f", p={t.pass_probability:.2f} ({t.prior_source})"
            )
            lines.append(
                f"- {t.first_at.date()} {t.signal_id} [{t.kind}] {t.verdict or '?'} — "
                f"{'powered' if t.powered else 'not powered'}: {t.prior_status}{prob}"
            )
    return "\n".join(lines)


def scoreboard(
    weeks: int = 6, now: Optional[datetime] = None
) -> Tuple[Optional[Dict], str]:
    """(report, reason). The report is None when the ledger cannot be read."""
    from alpha_research.audit import sources
    from core.paths import repo_root

    now = utc(now or datetime.now(timezone.utc))
    rows, why = sources.read_ledger()
    if rows is None:
        return None, why
    specs, errors = sources.read_specs()
    trials = build_trials(rows, specs, git_prior_reader(repo_root()))
    summaries = summarize(trials, recent_weeks(now, weeks))
    return {
        "generated_at": now.isoformat(),
        "powered_min": POWERED_MIN,
        "weeks": summaries,
        "trials": [
            dict(
                dataclasses.asdict(t),
                first_at=t.first_at.isoformat(),
                powered=t.powered,
            )
            for t in trials
            if t.week.isoformat() in {s["week_start"] for s in summaries}
        ],
        "spec_load_errors": errors,
        "markdown": render(summaries, trials, now),
    }, ""
