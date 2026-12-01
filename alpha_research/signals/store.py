"""Persist signal scores under ``data/signal_runs/<signal_id>/<spec_hash>/``.

Layout (gitignored; resolved in the main checkout so worktrees share it)::

    data/signal_runs/<signal_id>/<spec_hash>/scores.parquet
    data/signal_runs/<signal_id>/<spec_hash>/spec.json   # manifest + clock + lineage

One directory per economic spec: re-running a spec with a later research clock
overwrites it (the spec is the identity; ``spec.json`` records the clock used).
The evaluation battery (WP-2.2) writes ``signal_eval.json`` beside them.

A run that records nothing (a dry run, or a run whose ledger write failed) never writes
into the folder of a recorded run: the saved files of a recorded run are what its
research pack and the audit replay. When the spec has a recorded run, such a run with no
``root`` of its own writes under ``data/signal_runs/_dry/<id>/<spec_hash>/`` instead
(:func:`dry_run_root`).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd

from alpha_research.signals.spec import SignalManifest
from core.paths import shared_path

SIGNAL_RUNS_ENV = "SIGNAL_RUNS_ROOT"
DRY_DIR = "_dry"
_EVAL_FILES = ("signal_eval.json", "condition_eval.json")


def signal_runs_root() -> Path:
    override = os.getenv(SIGNAL_RUNS_ENV)
    return Path(override) if override else shared_path("data", "signal_runs")


def run_dir(manifest: SignalManifest, root: Optional[Path] = None) -> Path:
    return Path(root or signal_runs_root()) / manifest.signal_id / manifest.spec_hash()


def save_scores(
    manifest: SignalManifest,
    scores: pd.DataFrame,
    *,
    research_clock: pd.Timestamp,
    root: Optional[Path] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Path:
    """Write ``scores.parquet`` + ``spec.json``; returns the run directory."""
    out = run_dir(manifest, root)
    out.mkdir(parents=True, exist_ok=True)
    frame = scores.copy()
    frame.index.name = "date"
    frame.to_parquet(out / "scores.parquet")
    meta = {
        "signal_id": manifest.signal_id,
        "spec_hash": manifest.spec_hash(),
        "research_clock": str(pd.Timestamp(research_clock).date()),
        "first_date": str(frame.index[0].date()) if len(frame) else None,
        "last_date": str(frame.index[-1].date()) if len(frame) else None,
        "n_rows": int(len(frame)),
        "written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "manifest": manifest.model_dump(mode="json"),
        **(extra or {}),
    }
    (out / "spec.json").write_text(json.dumps(meta, indent=2, default=str))
    return out


def holds_recorded_run(folder: Path) -> bool:
    """True when ``folder`` holds a saved evaluation that is marked recorded.

    An evaluation file that cannot be read counts as recorded: the folder is left alone.
    """
    for name in _EVAL_FILES:
        path = Path(folder) / name
        if not path.exists():
            continue
        try:
            saved = json.loads(path.read_text())
        except (OSError, ValueError):
            return True
        if isinstance(saved, dict) and (saved.get("ledger") or {}).get("recorded"):
            return True
    return False


def dry_run_root(
    name: str, spec_hash: str, ledger: Any
) -> Tuple[Optional[Path], Optional[str]]:
    """Where a run that records nothing, and was given no ``root``, writes its files.

    ``(None, None)``: the spec has no recorded run, the default folder is free.
    ``(<signal runs>/_dry, reason)``: the spec has a recorded run, so this run's files go
    under ``_dry/`` and the recorded run's saved files stay as they are. A spec counts
    as recorded when the signal ledger holds a row for its hash, when the ledger cannot
    be read (nothing proves the folder is free), or when the saved evaluation in the
    default folder is marked recorded.
    """
    reason: Optional[str] = None
    try:
        row = ledger.latest(spec_hash)
    except (
        Exception
    ) as exc:  # noqa: BLE001 — an unreadable ledger proves nothing is free
        reason = (
            f"the signal ledger could not be read ({type(exc).__name__}), so nothing "
            "proves the run folder is free"
        )
    else:
        if row is not None:
            reason = (
                f"the spec has a recorded run: signal ledger row {row['id']} "
                f"({row['verdict']}, research clock {row['research_clock']})"
            )
    if reason is None and holds_recorded_run(signal_runs_root() / name / spec_hash):
        reason = "the saved evaluation in the run folder is marked recorded"
    if reason is None:
        return None, None
    return signal_runs_root() / DRY_DIR, reason


def load_scores(
    signal_id: str, spec_hash: str, root: Optional[Path] = None
) -> pd.DataFrame:
    path = Path(root or signal_runs_root()) / signal_id / spec_hash / "scores.parquet"
    if not path.exists():
        raise FileNotFoundError(f"no stored scores at {path}")
    return pd.read_parquet(path)


__all__ = [
    "DRY_DIR",
    "dry_run_root",
    "holds_recorded_run",
    "load_scores",
    "run_dir",
    "save_scores",
    "signal_runs_root",
]
