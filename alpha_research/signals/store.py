"""Persist signal scores under ``data/signal_runs/<signal_id>/<spec_hash>/``.

Layout (gitignored; resolved in the main checkout so worktrees share it)::

    data/signal_runs/<signal_id>/<spec_hash>/scores.parquet
    data/signal_runs/<signal_id>/<spec_hash>/spec.json   # manifest + clock + lineage

One directory per economic spec: re-running a spec with a later research clock
overwrites it (the spec is the identity; ``spec.json`` records the clock used).
The evaluation battery (WP-2.2) writes ``signal_eval.json`` beside them.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from alpha_research.signals.spec import SignalManifest
from core.paths import shared_path

SIGNAL_RUNS_ENV = "SIGNAL_RUNS_ROOT"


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


def load_scores(
    signal_id: str, spec_hash: str, root: Optional[Path] = None
) -> pd.DataFrame:
    path = Path(root or signal_runs_root()) / signal_id / spec_hash / "scores.parquet"
    if not path.exists():
        raise FileNotFoundError(f"no stored scores at {path}")
    return pd.read_parquet(path)


__all__ = ["load_scores", "run_dir", "save_scores", "signal_runs_root"]
