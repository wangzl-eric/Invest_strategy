"""Data tracker — append-only ledger of data-layer events + a rendered Markdown view.

``docs/data/ledger.jsonl`` is the source of truth: one JSON event per line, never
edited. ``docs/data/DATA_TRACKER.md`` is generated from it (current status per
dataset, open known issues, dated log) and must not be edited by hand; the
pre-commit hook runs ``check`` to keep the two in sync.

Events are written automatically by the ingest pipelines (``kind="ingest"``) and
the verification scripts (``kind="verify"``); people and agents add the rest with
the CLI:

    python -m alpha_research.quant_data.tracker note     <dataset> "text"
    python -m alpha_research.quant_data.tracker signoff  <dataset> --status WARN --by user --report <path>
    python -m alpha_research.quant_data.tracker issue    <dataset> FUT-KI-5 "what" --workaround "..."
    python -m alpha_research.quant_data.tracker resolve  <dataset> FUT-KI-5 "how it was fixed"
    python -m alpha_research.quant_data.tracker vendor   <dataset> VA-007 "what" --status "ticket draft"
    python -m alpha_research.quant_data.tracker render | check

A scheduled job that runs from a checkout kept clean (``scripts/jobs_checkout.sh``) sets
``DATA_TRACKER_SPOOL`` to a file outside git. Its events are appended there and the ledger is
not touched; a person folds them in from a work branch:

    python -m alpha_research.quant_data.tracker fold      # spooled events the ledger lacks

Folding never changes the spool, so nothing is lost if the branch is dropped, and folding
twice adds nothing. Without the variable every caller writes to the ledger, as before.

Standard library only, so the pre-commit hook runs without the project env.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

log = logging.getLogger(__name__)

KINDS = ("ingest", "verify", "signoff", "issue", "resolve", "vendor", "note")
_REPO = Path(__file__).resolve().parents[2]
SPOOL_ENV = "DATA_TRACKER_SPOOL"
SPOOL_DIR = "_tracker_spool"  # in the data lake, which git ignores
#: What a job may spool. The last sign-off in the ledger wins, so one folded in late could
#: bring an old sign-off back: sign-offs, issues and notes go straight to the ledger.
SPOOL_KINDS = ("ingest", "verify")


def _paths() -> tuple[Path, Path]:
    base = Path(os.getenv("DATA_TRACKER_DIR", str(_REPO / "docs" / "data")))
    return base / "ledger.jsonl", base / "DATA_TRACKER.md"


def read_events() -> list[dict[str, Any]]:
    ledger, _ = _paths()
    if not ledger.exists():
        return []
    return [
        json.loads(line) for line in ledger.read_text().splitlines() if line.strip()
    ]


def record(
    kind: str,
    dataset: str,
    summary: str,
    *,
    status: str = "",
    ref: str = "",
    item_id: str = "",
    details: Optional[dict[str, Any]] = None,
    when: Optional[str] = None,
) -> dict[str, Any]:
    """Append one event and re-render the tracker. Returns the event."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, got {kind!r}")
    ts = when or datetime.now(timezone.utc).isoformat(timespec="seconds")
    event = {
        "ts": ts,
        "date": ts[:10],
        "kind": kind,
        "dataset": dataset,
        "summary": summary,
    }
    for k, v in (("status", status), ("ref", _portable_ref(ref)), ("id", item_id)):
        if v:
            event[k] = v
    if details:
        event["details"] = details
    spool = os.getenv(SPOOL_ENV)
    if spool:
        if kind not in SPOOL_KINDS:
            raise ValueError(f"{kind!r} events are not spooled: unset {SPOOL_ENV}")
        event["spool_id"] = uuid.uuid4().hex
        Path(spool).parent.mkdir(parents=True, exist_ok=True)
        with Path(spool).open("a") as f:
            f.write(_line(event))
        return event
    ledger, md = _paths()
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a") as f:
        f.write(_line(event))
    md.write_text(render(read_events()))
    return event


def _line(event: dict[str, Any]) -> str:
    return json.dumps(event, ensure_ascii=False, sort_keys=True, default=str) + "\n"


def spool_files(lake_root: Optional[Path] = None) -> list[Path]:
    """Every job's spool in the lake (default: the shared lake of the main checkout)."""
    if lake_root is None:
        from core.paths import shared_path  # stdlib-only module

        lake_root = shared_path("data_lake")
    return sorted((Path(lake_root) / SPOOL_DIR).glob("*.jsonl"))


def unfolded(files: Iterable[Path]) -> list[dict[str, Any]]:
    """Spooled events this checkout's ledger does not have, oldest first.

    A line that is not a whole spooled event raises: skipping it would lose an event."""
    seen = {e["spool_id"] for e in read_events() if "spool_id" in e}
    out = []
    for path in files:
        for n, line in enumerate(Path(path).read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
                ok = event["kind"] in SPOOL_KINDS and all(
                    event[k] for k in ("ts", "date", "dataset", "summary", "spool_id")
                )
            except (ValueError, KeyError, TypeError):
                ok = False
            if not ok:
                raise ValueError(f"{path}, line {n}: not a spooled event")
            if event["spool_id"] not in seen:
                seen.add(event["spool_id"])
                out.append(event)
    return sorted(out, key=lambda e: e["ts"])


def fold(files: Iterable[Path]) -> list[dict[str, Any]]:
    """Append the unfolded events to the ledger and re-render. The spool is not changed."""
    events = unfolded(files)
    if events:
        ledger, md = _paths()
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.open("a") as f:
            f.writelines(_line(e) for e in events)
        md.write_text(render(read_events()))
    return events


def _portable_ref(ref: Any) -> str:
    """Repo-relative form of a path inside the repo (the ledger is committed to a
    public repo: never store a machine's absolute paths). URLs and paths outside
    the repo are returned unchanged."""
    ref = str(ref or "")
    if not ref or "://" in ref or not os.path.isabs(ref):
        return ref
    roots = [_REPO]
    try:  # a worktree writes the shared lake / runs in the main checkout
        from core.paths import shared_root  # stdlib-only module

        roots.append(shared_root())
    except ImportError:  # pragma: no cover - hook run without the repo on the path
        pass
    for root in roots:
        try:
            return Path(ref).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
    return ref


def record_safely(*args: Any, **kwargs: Any) -> None:
    """``record`` for pipelines: a tracker failure must never fail an ingest."""
    try:
        record(*args, **kwargs)
    except Exception as e:  # noqa: BLE001
        log.warning("data tracker: could not record event (%s)", e)


def record_ingest(dataset: str, manifest: Any, manifest_path: Any = "") -> None:
    """Record a finished ingest from an ``IngestManifest`` (success or failure)."""
    out = getattr(manifest, "outputs", {}) or {}
    anomalies = getattr(manifest, "anomalies", {}) or {}
    # month-partitioned pipelines (options) report rows per month written in this run
    monthly = {k: v for k, v in out.items() if isinstance(v, dict) and "rows" in v}
    if monthly and "rows" not in out:
        out = {
            "rows": sum(v["rows"] for v in monthly.values()),
            "sessions": [min(monthly), max(monthly)],
        }
    summary = (
        f"rows {out['rows']:,}"
        if "rows" in out
        else f"{len(getattr(manifest, 'files', []))} files"
    )
    if out.get("sessions"):
        summary += f", sessions {out['sessions'][0]} → {out['sessions'][-1]}"
    if manifest.status != "success":
        summary = f"FAILED: {manifest.error[:200]}"
    record_safely(
        "ingest",
        dataset,
        summary,
        status=manifest.status,
        ref=str(manifest_path),
        details={"jobs": getattr(manifest, "jobs", {}), "anomalies": anomalies},
    )


# ---------------------------------------------------------------- rendering


def _state(
    events: list[dict[str, Any]]
) -> tuple[dict[str, dict], dict[tuple[str, str], dict]]:
    datasets: dict[str, dict] = {}
    issues: dict[tuple[str, str], dict] = {}
    for e in events:
        d = datasets.setdefault(e["dataset"], {})
        if e["kind"] in SPOOL_KINDS:
            # by time: a folded event can stand after a newer one
            if e["kind"] not in d or e["ts"] >= d[e["kind"]]["ts"]:
                d[e["kind"]] = e
        elif e["kind"] == "signoff":
            d["signoff"] = e
        elif e["kind"] in ("issue", "vendor"):
            issues[(e["dataset"], e["id"])] = {**e, "open": True}
        elif e["kind"] == "resolve" and (e["dataset"], e["id"]) in issues:
            issues[(e["dataset"], e["id"])].update(open=False, resolved=e)
    return datasets, issues


def _cell(e: Optional[dict[str, Any]], with_summary: bool = False) -> str:
    if not e:
        return "—"
    s = f"{e.get('status', '')} {e['date']}".strip()
    return f"{s} · {e['summary']}" if with_summary else s


def render(events: list[dict[str, Any]]) -> str:
    datasets, issues = _state(events)
    lines = [
        "# Data Tracker",
        "",
        "<!-- GENERATED from docs/data/ledger.jsonl by alpha_research/quant_data/tracker.py."
        " Do not edit; add events with the CLI. -->",
        "",
        "Every data-layer event: ingests and verifications (recorded automatically),"
        " sign-offs, known issues, vendor anomalies and notes. Procedure:"
        " `docs/guides/data_verification_sop.md`; exceptions: `config/data_exceptions.yaml`.",
        "",
        "## Status by dataset",
        "",
        "| Dataset | Last ingest | Last verification | Sign-off | Open issues |",
        "|---|---|---|---|---|",
    ]
    for name in sorted(datasets):
        d = datasets[name]
        open_ids = [
            i for (ds, i), v in sorted(issues.items()) if ds == name and v["open"]
        ]
        lines.append(
            f"| `{name}` | {_cell(d.get('ingest'), True)} | {_cell(d.get('verify'))} "
            f"| {_cell(d.get('signoff'))} | {', '.join(open_ids) or '—'} |"
        )
    open_items = [v for v in issues.values() if v["open"]]
    lines += ["", f"## Open known issues ({len(open_items)})", ""]
    if not open_items:
        lines.append("None.")
    for v in sorted(open_items, key=lambda x: (x["dataset"], x["id"])):
        extra = v.get("details", {})
        lines.append(
            f"- **{v['id']}** (`{v['dataset']}`, {v['kind']}, since {v['date']}) — {v['summary']}"
        )
        for key in ("workaround", "fix", "status_note"):
            if extra.get(key):
                lines.append(f"  - {key.replace('_', ' ')}: {extra[key]}")
    lines += ["", "## Log", ""]
    by_date: dict[str, list[dict[str, Any]]] = {}
    for e in events:
        by_date.setdefault(e["date"], []).append(e)
    for day in sorted(by_date, reverse=True):
        lines += [f"### {day}", ""]
        for e in by_date[day]:
            tag = e["kind"] + (f" {e['status']}" if e.get("status") else "")
            ident = f" **{e['id']}**" if e.get("id") else ""
            ref = f" ([ref]({_link(e['ref'])}))" if e.get("ref") else ""
            lines.append(f"- `{tag}` `{e['dataset']}`{ident} — {e['summary']}{ref}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _link(ref: str) -> str:
    p = Path(ref) if Path(ref).is_absolute() else _REPO / ref
    try:
        return os.path.relpath(p.resolve(), _paths()[1].parent.resolve())
    except ValueError:
        return ref


# ---------------------------------------------------------------- CLI


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m alpha_research.quant_data.tracker",
        description=__doc__.split("\n")[0],
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("note", help="free-text note on a dataset")
    n.add_argument("dataset")
    n.add_argument("text")
    n.add_argument("--ref", default="", help="path or URL with the details")
    s = sub.add_parser("signoff", help="record a sign-off of the latest verification")
    s.add_argument("dataset")
    s.add_argument("--status", required=True, choices=["PASS", "WARN"])
    s.add_argument("--by", required=True)
    s.add_argument("--report", default="")
    s.add_argument("--text", default="signed off")
    for name, kind in (("issue", "issue"), ("vendor", "vendor")):
        i = sub.add_parser(name, help=f"open a {kind} item")
        i.add_argument("dataset")
        i.add_argument("id")
        i.add_argument("text")
        i.add_argument("--workaround", default="")
        i.add_argument("--fix", default="")
        i.add_argument("--status", dest="status_note", default="")
        i.add_argument("--ref", default="")
    r = sub.add_parser("resolve", help="close a known issue or vendor item")
    r.add_argument("dataset")
    r.add_argument("id")
    r.add_argument("text")
    sub.add_parser("render", help="re-render DATA_TRACKER.md from the ledger")
    sub.add_parser(
        "check", help="fail if DATA_TRACKER.md is out of sync with the ledger"
    )
    o = sub.add_parser("fold", help="append the jobs' spooled events to the ledger")
    o.add_argument(
        "spool",
        nargs="*",
        type=Path,
        help=f"spool files (default: the shared lake's {SPOOL_DIR}/*.jsonl)",
    )
    a = p.parse_args(argv)

    _, md = _paths()
    if a.cmd == "render":
        md.write_text(render(read_events()))
    elif a.cmd == "check":
        if not md.exists() or md.read_text() != render(read_events()):
            print(
                f"{md} is out of sync with the ledger — run: python -m alpha_research.quant_data.tracker render"
            )
            return 1
    elif a.cmd == "fold":
        added = fold(a.spool or spool_files())
        print(f"{len(added)} events folded into {_paths()[0]}")
    elif a.cmd == "note":
        record("note", a.dataset, a.text, ref=a.ref)
    elif a.cmd == "signoff":
        record(
            "signoff",
            a.dataset,
            a.text,
            status=a.status,
            ref=a.report,
            details={"by": a.by},
        )
    elif a.cmd in ("issue", "vendor"):
        extra = {
            k: getattr(a, k)
            for k in ("workaround", "fix", "status_note")
            if getattr(a, k)
        }
        record(a.cmd, a.dataset, a.text, item_id=a.id, ref=a.ref, details=extra or None)
    elif a.cmd == "resolve":
        record("resolve", a.dataset, a.text, item_id=a.id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
