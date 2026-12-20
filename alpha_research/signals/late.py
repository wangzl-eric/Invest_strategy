"""Enter a run in the ledgers after the fact, from its committed record (G200, 2026-12-21).

    python -m alpha_research.signals ledger-late <entries.json>           # check and show
    python -m alpha_research.signals ledger-late <entries.json> --write   # record

Some runs counted as a look or a trial when they were made and never got a ledger row (G199,
``docs/plans/2026-12-21_g199_unrecorded_trials.md``). A row for such a run must not look like
an ordinary one, and nothing in it may be typed from memory:

* ``created_at`` is the moment of writing. The run's own time goes in ``ran_at``.
* The row's identity is ``log:`` plus the sha256 of the run's record: one line of a ``.jsonl``
  log, or a whole ``.json`` file, as committed. These runs never had a spec hash, and this one
  cannot be taken for one.
* The named commit must be on ``origin/main``; its full hash is stored, so the source cannot move.
* Every number is read from the record at that commit (``from_source``), never from the
  entries file. The trial count is the one number an entry states, and ``n_trials_from`` names
  the file and the sentence it comes from; the sentence must be there and must say that number.
* A book's verdict is one of ``LATE_VERDICTS``, and the record's own verdict, if it has one.
* One run has one row: the same key, ``run_id``, or path, run and time is refused.
* What the run did not save stays empty. The family-adjusted p of a late row is never filled
  in: it was not computed when the run was made.
* Late rows are looks (``signal_ledger``, verdict ``EDA_LOOK``) or book trials
  (``experiment_ledger``). A screen is recorded by the screen itself. A late PASS is refused:
  that would be a new verdict, and it is the owner's.

One entry (the file holds ``{"entries": [...]}``)::

    {"table": "experiment_ledger",
     "source": {"pr": 322, "commit": "89e70238", "path": "<log>.jsonl", "run": "R1 test years"},
     "ran_at": "2026-12-16T11:21:52+08:00",
     "fields": {"hypothesis_id": "...", "strategy_id": "...", "run_id": "late:...",
                "family": "...", "verdict": "...", "n_trials_declared": 5,
                "n_trials_effective": 5, ...},
     "n_trials_from": {"path": "<plan>.md", "quote": "DSR 0.73 at five trials"},
     "from_source": {"sharpe": "number.sharpe", "dsr": "<other file>.json::dsr_chosen"},
     "family_reason": "why this family, in one or two sentences"}

A look adds ``"p_value_from_t": true`` (one-sided, from ``ic_tstat``) and ``"looks_file"``, the
``p7_looks.json`` of its EDA folder, which ``--write`` brings in step. All entries are checked
before any is written. The rows and the looks files are written together or not at all.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import posixpath
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy.orm import Session

from alpha_research.signals.ledger import EDA_LOOK_VERDICT
from core.models import ExperimentLedger, SignalLedger

ROOT = Path(__file__).resolve().parents[2]
KEY_PREFIX = "log:"
TABLES = {"signal_ledger": SignalLedger, "experiment_ledger": ExperimentLedger}
KEY_COLUMN = {"signal_ledger": "spec_hash", "experiment_ledger": "manifest_hash"}
REQUIRED = {
    "signal_ledger": ("signal_id", "family", "verdict", "evidence_tier", "idea_ids"),
    "experiment_ledger": (
        "hypothesis_id",
        "strategy_id",
        "family",
        "run_id",
        "verdict",
        "evidence_tier",
        "idea_ids",
        "n_trials_declared",
        "n_trials_effective",
    ),
}
#: The only verdicts a late book trial may carry. None of them is a pass: that is the owner's.
LATE_VERDICTS = ("FAIL", "BASE", "NOT_PROMOTED")
MAIN = "refs/remotes/origin/main"
LOOKS_NAME = "p7_looks.json"
#: Set by this module, never by an entry.
OWN = {"id", "created_at", "recorded_late", "ran_at", "source_ref", "version"}
#: Never computed when the run was made, so never filled in afterwards.
STAY_EMPTY = {"bh_adjusted_p", "n_family_specs", "psr"}
#: Numbers a person may state in the entries file: they are counts a plan declared.
DECLARED = {"n_trials_declared", "n_trials_effective", "final_run"}
MAX_LOOKS = 3  # per card, as in knowledge.shared.eda.predictive
_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty"
).split()


class LateEntryRefused(ValueError):
    """An entry the ledger may not take; the message lists every reason."""


# --- the committed record ----------------------------------------------------------------


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True)


def resolve_commit(commit: str, root: Path = ROOT) -> str:
    """The full hash of ``commit``, which must be on ``origin/main`` as this clone knows it."""
    got = _git(
        root,
        "rev-parse",
        "--verify",
        "--quiet",
        "--end-of-options",
        f"{commit}^{{commit}}",
    )
    if got.returncode:
        raise LateEntryRefused(f"commit {commit!r} is not in this clone")
    sha = got.stdout.decode().strip()
    if _git(root, "merge-base", "--is-ancestor", sha, MAIN).returncode:
        raise LateEntryRefused(
            f"commit {commit!r} is not on origin/main (if it was merged, run `git fetch`)"
        )
    return sha


def _plain(path: Any) -> bool:
    """One spelling per file: relative to the repo root, no ``.`` or ``..``."""
    return (
        isinstance(path, str)
        and path not in ("", ".")
        and posixpath.normpath(path) == path
        and not path.startswith(("/", ".."))
    )


def _show(commit: str, path: str, root: Path) -> bytes:
    if not _plain(path):
        raise LateEntryRefused(f"{path!r} is not a plain path from the repo root")
    got = _git(root, "show", f"{commit}:{path}")
    if got.returncode:
        raise LateEntryRefused(f"{path} is not in commit {commit}")
    return got.stdout


def read_record(
    source: Dict[str, Any], ran_at: str, root: Path = ROOT
) -> Dict[str, Any]:
    """The run's record and its key: ``{"key": "log:...", "record": {...}}``."""
    blob = _show(source["commit"], source["path"], root)
    if source["path"].endswith(".jsonl"):
        hits = []
        for line in blob.splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("run") == source.get("run") and rec.get("time") == ran_at:
                hits.append((line, rec))
        if len(hits) != 1:
            raise LateEntryRefused(
                f"{source['path']} has {len(hits)} lines with run {source.get('run')!r} "
                f"at {ran_at}; exactly one is needed"
            )
        blob, rec = hits[0]
    else:
        rec = json.loads(blob)
        if rec.get("time") != ran_at:
            raise LateEntryRefused(
                f"{source['path']} says the run was at {rec.get('time')}, not {ran_at}"
            )
    return {"key": KEY_PREFIX + hashlib.sha256(blob).hexdigest(), "record": rec}


def _pick(record: Any, dotted: str) -> Any:
    for part in dotted.split("."):
        if not isinstance(record, dict) or part not in record:
            raise LateEntryRefused(f"the record has no field {dotted!r}")
        record = record[part]
    return record


def _verdicts(record: Any) -> List[Any]:
    """Every value the record gives under the name ``verdict``, at any depth."""
    if isinstance(record, list):
        return [v for x in record for v in _verdicts(x)]
    if not isinstance(record, dict):
        return []
    return [
        v
        for k, x in record.items()
        for v in ([x] if str(k).lower() == "verdict" else _verdicts(x))
    ]


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _states(sentence: str, n: int) -> bool:
    """Does the sentence say ``n``, in digits or as an English word?"""
    said = rf"(?<![\w.]){n}(?![\w]|\.\d)"
    if n < len(_WORDS):
        said += rf"|\b{_WORDS[n]}\b"
    return re.search(said, sentence, re.I) is not None


def _count_problem(entry: Dict[str, Any], commit: str, root: Path) -> Optional[str]:
    """Why a book's trial count does not stand on the sentence it names, or None."""
    told = entry.get("n_trials_from") or {}
    quote = " ".join(str(told.get("quote") or "").split())
    if not told.get("path") or not quote:
        return "no n_trials_from: name the file and quote the sentence the count comes from"
    at = resolve_commit(told["commit"], root) if told.get("commit") else commit
    text = _show(at, told["path"], root).decode("utf-8", "replace")
    if quote not in " ".join(text.split()):
        return f"{told['path']} does not say {quote!r}"
    for k in ("n_trials_declared", "n_trials_effective"):
        if not _states(quote, entry["fields"][k]):
            return f"{k} is {entry['fields'][k]}, which {quote!r} does not say"
    return None


# --- one entry -> one row ------------------------------------------------------------------


def build_row(entry: Dict[str, Any], root: Path = ROOT) -> Dict[str, Any]:
    """The columns of one late row, every number read from the committed record."""
    table = entry.get("table")
    if table not in TABLES:
        raise LateEntryRefused(f"unknown table {table!r}")
    source, ran_at = entry.get("source") or {}, str(entry.get("ran_at") or "")
    fields, picked = dict(entry.get("fields") or {}), entry.get("from_source") or {}
    problems: List[str] = []

    for k in ("pr", "commit", "path"):
        if not source.get(k):
            problems.append(f"source has no {k}")
    if not str(entry.get("family_reason") or "").strip():
        problems.append("no family_reason: say why the run belongs to this family")
    problems += [f"{k} is missing" for k in REQUIRED[table] if not fields.get(k)]
    for path in (source.get("path"), entry.get("looks_file")):
        if path and not _plain(path):
            problems.append(f"{path!r} is not a plain path from the repo root")
    columns = {c.name for c in TABLES[table].__table__.columns}
    numeric = {
        c.name
        for c in TABLES[table].__table__.columns
        if str(c.type) in ("FLOAT", "INTEGER")
    }
    for k in [*fields, *picked]:
        if k not in columns:
            problems.append(f"{table} has no column {k}")
        elif k in OWN or k == KEY_COLUMN[table]:
            problems.append(f"{k} is set by the command, not by an entry")
        elif k in STAY_EMPTY:
            problems.append(f"{k} was not computed when the run was made: leave it out")
    for k in fields:
        if k in numeric and k not in DECLARED | OWN | STAY_EMPTY:
            problems.append(f"{k} is a number: read it from the record (from_source)")
    if "p_value" in picked:
        problems.append("p_value comes from the record's t (p_value_from_t)")

    verdict = fields.get("verdict")
    if table == "signal_ledger":
        if verdict != EDA_LOOK_VERDICT:
            problems.append(
                f"signal_ledger takes late rows of verdict {EDA_LOOK_VERDICT} only; a "
                "screen is recorded by `signals screen` / `condition`"
            )
        card = str(fields.get("idea_ids") or "")
        if not str(fields.get("signal_id") or "").startswith(f"eda:{card}:"):
            problems.append("signal_id must be eda:<card>:<look>")
        if not entry.get("looks_file"):
            problems.append("a look needs looks_file, the p7_looks.json of its EDA")
        elif posixpath.basename(str(entry["looks_file"])) != LOOKS_NAME:
            problems.append(f"looks_file must be a {LOOKS_NAME}")
    else:
        if verdict not in LATE_VERDICTS:
            problems.append(
                f"verdict {verdict!r} is not one a late row may carry "
                f"({', '.join(LATE_VERDICTS)}); a pass is the owner's"
            )
        if not str(fields.get("run_id") or "").startswith("late:"):
            problems.append("run_id must start with 'late:' (there is no run folder)")
        if "sharpe" not in picked:
            problems.append("a book needs its sharpe, read from the record")
        counts = [fields.get(k) for k in ("n_trials_declared", "n_trials_effective")]
        if any(type(n) is not int or n < 1 for n in counts) or counts[1] < counts[0]:
            problems.append(
                "n_trials_declared and n_trials_effective are whole numbers from 1 up, "
                "the second not below the first"
            )
    try:
        at = datetime.fromisoformat(ran_at)
        if at.tzinfo is None:
            problems.append("ran_at has no time zone")
        elif at >= datetime.now(timezone.utc):
            problems.append("ran_at is in the future")
    except ValueError:
        problems.append(f"ran_at {ran_at!r} is not an ISO time")
    if problems:
        raise LateEntryRefused("; ".join(problems))

    source = {**source, "commit": resolve_commit(str(source["commit"]), root)}
    found = read_record(source, ran_at, root)
    if table == "experiment_ledger":
        told = [v for v in _verdicts(found["record"]) if v != verdict]
        if told:
            raise LateEntryRefused(
                f"the record's verdict is {told[0]!r}, not {verdict}"
            )
        why = _count_problem(entry, source["commit"], root)
        if why:
            raise LateEntryRefused(why)
    row = {**fields, KEY_COLUMN[table]: found["key"]}
    for column, where in picked.items():
        other, _, dotted = where.rpartition("::")
        rec = (
            json.loads(_show(source["commit"], other, root))
            if other
            else found["record"]
        )
        row[column] = _pick(rec, dotted)
        if column in numeric and not _is_number(row[column]):
            raise LateEntryRefused(
                f"{column} is {row[column]!r} in the record, not a number"
            )
    if entry.get("p_value_from_t"):
        t = row.get("ic_tstat")
        if table != "signal_ledger" or not _is_number(t):
            raise LateEntryRefused("p_value_from_t needs a look with a finite ic_tstat")
        row["p_value"] = NormalDist().cdf(-float(t))
    row.update(
        recorded_late=True,
        ran_at=ran_at,
        source_ref=f"PR {source['pr']} · {source['commit']} · {source['path']}",
    )
    return row


def load_entries(path: Path | str) -> List[Dict[str, Any]]:
    entries = json.loads(Path(path).read_text()).get("entries") or []
    if not entries:
        raise LateEntryRefused(f"{path} has no entries")
    return entries


# --- against the ledger ----------------------------------------------------------------------


def _run_of(source_ref: str, key: str, root: Path) -> Optional[tuple]:
    """(path, run name) of a late row, read back from its own source by its key."""
    _, commit, path = source_ref.split(" · ", 2)
    try:
        blob = _show(commit, path, root)
    except LateEntryRefused:
        return None
    if not path.endswith(".jsonl"):
        return path, None
    for line in blob.splitlines():
        if KEY_PREFIX + hashlib.sha256(line).hexdigest() == key:
            return path, json.loads(line).get("run")
    return None


def _same_run(
    session: Session,
    table: str,
    row: Dict[str, Any],
    batch: Sequence[Dict[str, Any]],
    root: Path,
) -> Optional[str]:
    """Where this path, run and time are already held, whatever the key or the commit."""
    held = [
        (
            f"in {name} (row {o.id})",
            o.source_ref,
            getattr(o, KEY_COLUMN[name]),
            o.ran_at,
        )
        for name, model in TABLES.items()
        for o in session.query(model).filter(model.recorded_late.is_(True))
    ] + [
        ("in the entries file", r["source_ref"], r[KEY_COLUMN[t]], r["ran_at"])
        for t, r in batch
    ]
    at = datetime.fromisoformat(row["ran_at"])
    mine = _run_of(row["source_ref"], row[KEY_COLUMN[table]], root)
    for where, source_ref, key, ran_at in held:
        if source_ref.split(" · ", 2)[2] != mine[0]:
            continue
        # a source that cannot be read back is taken to be the same run
        if datetime.fromisoformat(ran_at) == at and _run_of(source_ref, key, root) in (
            mine,
            None,
        ):
            return f"the same path, run and time are already {where}"
    return None


def _against_ledger(
    session: Session,
    table: str,
    row: Dict[str, Any],
    batch: Sequence[Dict[str, Any]],
    root: Path,
) -> Optional[str]:
    from alpha_research.planted.marker import refuse_simulated

    refuse_simulated(
        "a late ledger row",
        row["family"],
        row.get("signal_id"),
        row.get("strategy_id"),
        row.get("hypothesis_id"),
    )
    key = row[KEY_COLUMN[table]]
    for name, model in TABLES.items():
        held = session.query(model.id).filter(getattr(model, KEY_COLUMN[name]) == key)
        if held.first() is not None:
            return f"already in {name} (row {held.first()[0]})"
    if any(key == r[KEY_COLUMN[t]] for t, r in batch):
        return "listed twice in the entries file"
    if table == "experiment_ledger":
        run_id = row["run_id"]
        held = session.query(ExperimentLedger.id).filter_by(run_id=run_id).first()
        if held is not None:
            return f"run_id {run_id} is already in {table} (row {held[0]})"
        if any(run_id == r.get("run_id") for _, r in batch):
            return f"run_id {run_id} is listed twice in the entries file"
    again = _same_run(session, table, row, batch, root)
    if again:
        return again
    if table == "signal_ledger":
        names = [
            n
            for (n,) in session.query(SignalLedger.signal_id)
            .filter(SignalLedger.verdict == EDA_LOOK_VERDICT)
            .all()
        ] + [r["signal_id"] for t, r in batch if t == "signal_ledger"]
        if row["signal_id"] in names:
            return f"{row['signal_id']} already has a ledger row"
        prefix = re.match(r"eda:[^:]+:", row["signal_id"]).group(0)
        if sum(n.startswith(prefix) for n in names) >= MAX_LOOKS:
            return f"the card already has {MAX_LOOKS} looks"
    return None


def late_entries(
    entries: Sequence[Dict[str, Any]],
    session: Session,
    *,
    write: bool = False,
    root: Path = ROOT,
) -> List[Dict[str, Any]]:
    """Check every entry; with ``write``, add them all in one transaction.

    Returns one dict per entry: ``table``, ``row`` (the columns), ``family_reason`` and, once
    written, ``id``. Raises :class:`LateEntryRefused` with every reason when any entry fails.
    """
    batch: List[tuple] = []
    problems: List[str] = []
    for i, entry in enumerate(entries, 1):
        name = (entry.get("fields") or {}).get("strategy_id") or (
            entry.get("fields") or {}
        ).get("signal_id", "")
        try:
            row = build_row(entry, root)
            why = _against_ledger(session, entry["table"], row, batch, root)
            if not why and entry["table"] == "signal_ledger":
                _other_looks(root / entry["looks_file"], row)
        except LateEntryRefused as exc:
            why, row = str(exc), None
        if why:
            problems.append(f"entry {i} ({name}): {why}")
        else:
            batch.append((entry["table"], row))
    if problems:
        raise LateEntryRefused("\n".join(problems))

    out: List[Dict[str, Any]] = [
        {
            "table": table,
            "row": row,
            "family_reason": entry["family_reason"],
            "n_trials_from": entry.get("n_trials_from"),
        }
        for (table, row), entry in zip(batch, entries)
    ]
    if write:
        _write(out, entries, session, root)
    return out


def _write(
    out: List[Dict[str, Any]],
    entries: Sequence[Dict[str, Any]],
    session: Session,
    root: Path,
) -> None:
    """The rows and the looks files, both or neither: the files go first, the commit last."""
    before: Dict[Path, Optional[bytes]] = {}
    try:
        for done in out:
            table, row = done["table"], done["row"]
            if table == "experiment_ledger":
                # the next version of its hypothesis, as TrialLedger.plan_trial numbers them
                known = (
                    session.query(ExperimentLedger.manifest_hash)
                    .filter_by(hypothesis_id=row["hypothesis_id"])
                    .distinct()
                    .count()
                )
                row["version"] = known + 1
            obj = TABLES[table](**row)
            session.add(obj)
            session.flush()
            done["id"] = obj.id
        for done, entry in zip(out, entries):
            if done["table"] == "signal_ledger":
                path = root / entry["looks_file"]
                before.setdefault(path, path.read_bytes() if path.exists() else None)
                looks = _other_looks(path, done["row"]) + [_look_record(done)]
                _replace(
                    path,
                    (json.dumps(looks, indent=2, ensure_ascii=False) + "\n").encode(),
                )
        session.commit()
    except BaseException:
        session.rollback()
        for path, old in before.items():
            if old is not None:
                _replace(path, old)
            elif path.exists():
                path.unlink()
        raise


def _replace(path: Path, blob: bytes) -> None:
    """Write beside the file, then swap: a half-written file is never seen."""
    part = path.with_name(path.name + ".part")
    try:
        part.write_bytes(blob)
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def _other_looks(path: Path, row: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The looks the file lists besides this one; refused when the file cannot take it."""
    if not path.parent.is_dir():
        raise LateEntryRefused(f"looks_file: the folder {path.parent.name} is missing")
    try:
        looks = json.loads(path.read_text()) if path.exists() else []
    except ValueError:
        looks = None
    if not isinstance(looks, list) or not all(isinstance(x, dict) for x in looks):
        raise LateEntryRefused(f"looks_file: {path.name} is not a list of looks")
    same = [x for x in looks if x.get("signal_id") == row["signal_id"]]
    if any(x.get("spec_hash") != row["spec_hash"] for x in same):
        raise LateEntryRefused(
            f"looks_file: {path.name} lists another {row['signal_id']}"
        )
    return [x for x in looks if x not in same]


def _look_record(done: Dict[str, Any]) -> Dict[str, Any]:
    """The look's entry in its EDA folder, in the shape ``predictive.run_look`` writes."""
    row = done["row"]
    return {
        "card": row["idea_ids"],
        "look_id": row["signal_id"].rsplit(":", 1)[1],
        "family": row["family"],
        "evidence_tier": row["evidence_tier"],
        "horizon": row.get("primary_horizon"),
        "signal_id": row["signal_id"],
        "spec_hash": row["spec_hash"],
        "research_clock": row.get("research_clock"),
        "ic_mean": row.get("ic_mean"),
        "t": row.get("ic_tstat"),
        "p_value": row.get("p_value"),
        "recorded": True,
        "ledger_id": done["id"],
        "recorded_late": True,
        "ran_at": row["ran_at"],
        "source_ref": row["source_ref"],
    }


def describe(done: Dict[str, Any]) -> str:
    row = done["row"]
    name = row.get("signal_id") or f"{row['hypothesis_id']} / {row['strategy_id']}"
    skip = {"signal_id", "hypothesis_id", "strategy_id", "source_ref", "recorded_late"}
    head = f"{done['table']} {'row ' + str(done['id']) if 'id' in done else '(new)'}"
    lines = [
        f"{head}  {name}",
        "    " + " · ".join(f"{k} {v}" for k, v in row.items() if k not in skip),
        f"    from {row['source_ref']}",
        f"    family: {done['family_reason']}",
    ]
    told = done.get("n_trials_from")
    if told:
        lines.append(f"    trials: {told['path']} says {told['quote']!r}")
    return "\n".join(lines)


__all__ = [
    "LATE_VERDICTS",
    "LateEntryRefused",
    "build_row",
    "describe",
    "late_entries",
    "load_entries",
    "read_record",
    "resolve_commit",
]
