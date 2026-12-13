"""Weekly scoreboard of the research lead (UP-24; the DX44 metric).

Per DX23 trial week (Monday 00:00 SGT to the next Monday) it counts:

* trials: specs whose first signal-ledger row falls in the week. A re-run of a spec that was
  already screened is not a new trial, because a trial's identity is its spec hash. A
  research-pack re-run (ledger hash ``<hash>:rerunN``, verdict ``HELD:...``) is skipped too:
  it is not a new trial (DX23), and its held verdict waits for the owner's sign-off;
* powered: trials with a prior written for that spec hash, committed before the trial ran,
  whose pass probability reaches the pre-trial line in force when the prior was written: 20%
  (DX44), 10% for priors written from 2026-12-13 01:30 SGT (DX130). Past weeks do not change;
* passes: trials whose latest verdict is PASS;
* expected passes: the sum of the registered pass probabilities. The lead compares it with
  the passes every quarter.

A trial counts as not powered, with the reason, when it has no prior, only a prior written for
another spec hash, a prior committed only after the trial, or a prior never committed. Priors
are matched on the spec hash alone, over every committed version of every ``prior.json`` under
``alpha_research/research/``, so moving a spec folder or renaming its id after the trial
changes nothing.

It only reads: the ``signal_ledger`` table, the spec files, and the git history of the
``prior.json`` files. Formal reviews, gate passes and the book-vs-60/40 gap (DX26) are not
counted here. The lead reports them from the pool and the latest book run.

    python -m alpha_research.lead scoreboard [--weeks 6] [--json]
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from alpha_research.audit.checks import LedgerRow, SpecFile
from alpha_research.lead.plan import (
    DX130_FROM,
    POWERED_MIN,
    POWERED_MIN_BEFORE_DX130,
    SGT,
    utc,
    week_start,
)
from alpha_research.lead.prior import PRIOR_FILE, Prior, PriorError, parse_prior

REGISTERED = "registered"
RERUN_MARK = ":rerun"  # research-pack re-runs (alpha_research/research_pack/rerun.py)
RESEARCH_DIR = "alpha_research/research"
PRIOR_PATHSPEC = f":(glob){RESEARCH_DIR}/**/{PRIOR_FILE}"

# One committed version of a prior.json: (its parsed JSON, the commit time in UTC).
Version = Tuple[dict, datetime]


def is_rerun(spec_hash: str) -> bool:
    return RERUN_MARK in spec_hash


@dataclasses.dataclass(frozen=True)
class Trial:
    signal_id: str
    spec_hash: str
    kind: str  # "signal" | "condition" | "unknown"
    first_at: datetime  # UTC, the spec hash's first ledger row
    verdict: str  # the latest row's verdict
    pass_probability: Optional[float]  # from the registered prior only
    prior_source: str  # "up8_table" | "rule_set_{2,3}_table" | "manual" | ""
    prior_status: str  # REGISTERED, or why the trial is not counted as powered
    pretrial_line: Optional[float] = None  # of the registered prior (DX130)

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
            and self.pretrial_line is not None
            and self.pass_probability >= self.pretrial_line
        )

    @property
    def passed(self) -> bool:
        return self.verdict.strip().upper() == "PASS"


@dataclasses.dataclass
class PriorIndex:
    """Committed versions of the priors by spec hash, the spec hashes that have a prior on
    disk now, and the spec ids that have a committed prior for any hash."""

    by_hash: Dict[str, List[Version]] = dataclasses.field(default_factory=dict)
    on_disk: Set[str] = dataclasses.field(default_factory=set)
    spec_ids: Set[str] = dataclasses.field(default_factory=set)

    def add(self, raw: object, committed_at: datetime) -> None:
        if not isinstance(raw, dict):
            return
        spec_hash, spec_id = raw.get("spec_hash"), raw.get("spec_id")
        if isinstance(spec_hash, str) and spec_hash:
            self.by_hash.setdefault(spec_hash, []).append((raw, utc(committed_at)))
        if isinstance(spec_id, str) and spec_id:
            self.spec_ids.add(spec_id)

    def versions(self, spec_hash: str) -> List[Version]:
        """Newest first."""
        return sorted(self.by_hash.get(spec_hash, []), key=lambda v: v[1], reverse=True)


def _json(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def git_prior_index(root: Path) -> PriorIndex:
    """Every committed version of every ``prior.json`` under the research tree, on the
    checked-out branch, plus the priors on disk now."""

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)

    index = PriorIndex()
    log = git("log", "--format=@@ %H %cI", "--name-only", "--", PRIOR_PATHSPEC)
    if log.returncode == 0:
        commit, committed_at = "", None
        for line in log.stdout.splitlines():
            line = line.strip()
            if line.startswith("@@ "):
                _, commit, when = line.split(maxsplit=2)
                committed_at = utc(datetime.fromisoformat(when))
            elif line and commit and committed_at is not None:
                shown = git("show", f"{commit}:{line}")
                if (
                    shown.returncode == 0
                ):  # not when the commit deleted or moved the file
                    index.add(_json(shown.stdout), committed_at)
    research = root / RESEARCH_DIR
    if research.is_dir():
        for path in research.rglob(PRIOR_FILE):
            try:
                raw = _json(path.read_text())
            except OSError:
                continue
            if isinstance(raw, dict) and isinstance(raw.get("spec_hash"), str):
                index.on_disk.add(raw["spec_hash"])
    return index


def _judge(
    versions: List[Version],
    on_disk: bool,
    other_hash: bool,
    spec_hash: str,
    trial_at: datetime,
) -> Tuple[Optional[Prior], str]:
    """The newest valid prior committed before the trial, and the status."""
    if not versions:
        if on_disk:
            return None, "prior not committed"
        if other_hash:
            return None, "prior written for another spec hash"
        return None, "no prior"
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
        return prior, REGISTERED
    if late:
        return None, "prior committed after the trial"
    return None, "no valid prior for this spec hash"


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


def build_trials(
    rows: Sequence[LedgerRow], specs: Sequence[SpecFile], priors: PriorIndex
) -> List[Trial]:
    """One trial per spec hash, judged against the priors committed for that hash."""
    first, latest = _first_and_latest(rows)
    kind_by_hash: Dict[str, str] = {}
    kind_by_id: Dict[str, str] = {}
    for s in specs:
        kind_by_hash.setdefault(s.spec_hash, s.kind)
        kind_by_id.setdefault(s.spec_id, s.kind)
    trials = []
    for spec_hash, row in first.items():
        trial_at = utc(row.created_at)
        versions = priors.versions(spec_hash)
        prior, status = _judge(
            versions,
            spec_hash in priors.on_disk,
            row.signal_id in priors.spec_ids,
            spec_hash,
            trial_at,
        )
        prior_kind = next(
            (str(raw["spec_kind"]) for raw, _ in versions if raw.get("spec_kind")), ""
        )
        trials.append(
            Trial(
                signal_id=row.signal_id,
                spec_hash=spec_hash,
                kind=kind_by_hash.get(spec_hash)
                or kind_by_id.get(row.signal_id)
                or prior_kind
                or "unknown",
                first_at=trial_at,
                verdict=latest[spec_hash].verdict or "",
                pass_probability=prior.pass_probability if prior else None,
                prior_source=prior.source if prior else "",
                prior_status=status,
                pretrial_line=prior.pretrial_line if prior else None,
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
        "Powered = a prior committed before the trial with pass probability >= "
        f"{POWERED_MIN:.0%} (DX130), or {POWERED_MIN_BEFORE_DX130:.0%} for a prior written "
        f"before {DX130_FROM:%Y-%m-%d %H:%M} SGT.",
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
                else f", p={t.pass_probability:.2f} ({t.prior_source}), "
                f"line {t.pretrial_line:.0%}"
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
    trials = build_trials(rows, specs, git_prior_index(repo_root()))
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
