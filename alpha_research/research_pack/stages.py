"""Saved stages of one research run: the receipts the notebook and report are built on.

Layout, inside the run directory (``data/signal_runs/<signal_id>/<spec_hash>/``)::

    stages/manifest.json            # every entry + the run fingerprint
    stages/01_data/<kind.field>.parquet
    stages/02_features/<name>.parquet
    stages/03_scores/scores.parquet
    stages/04_eval/<name>.parquet | battery.json
    stages/05_portfolio/<name>.parquet
    stages/05b_native/<name>.parquet | native.json   # replay on the native engine
    stages/06_verdict/verdict.json

Each entry records its content hash (pandas row hashes for frames, canonical JSON for
dicts), so a replay can prove it reproduced the recorded run. The **fingerprint** ties a
run together: spec hash, research clock, code commit, a digest of the input data and a
digest of every stage. The notebook and the report both carry it; ``research_pack check``
compares them.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from core.paths import repo_root

STAGES = (
    "01_data",
    "02_features",
    "03_scores",
    "04_eval",
    "05_portfolio",
    "05b_native",  # integer-share replay on the native event-driven engine
    "06_verdict",
)
MANIFEST = "manifest.json"


class StageMismatch(AssertionError):
    """A replayed value differs from the saved stage."""


def _json_default(o: Any) -> Any:
    if isinstance(o, pd.Timestamp):
        return str(o.date()) if o == o.normalize() else o.isoformat()
    if isinstance(o, (np.integer, np.floating, np.bool_)):
        return o.item()
    return str(o)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, default=_json_default, allow_nan=True)


def _as_frame(obj: pd.DataFrame | pd.Series) -> pd.DataFrame:
    frame = (
        obj.to_frame(obj.name if obj.name is not None else "value")
        if isinstance(obj, pd.Series)
        else obj
    )
    frame = frame.copy()
    frame.columns = [str(c) for c in frame.columns]
    frame.attrs = (
        {}
    )  # values only: attrs (e.g. the loader's open prices) are not a stage
    return frame


def content_hash(obj: Any) -> str:
    """Stable hash of a frame (values, index, columns) or of a JSON-able object."""
    h = hashlib.sha256()
    if isinstance(obj, (pd.DataFrame, pd.Series)):
        frame = _as_frame(obj)
        h.update(
            canonical_json(
                [list(frame.columns), [str(t) for t in frame.dtypes]]
            ).encode()
        )
        h.update(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes())
    else:
        h.update(canonical_json(obj).encode())
    return h.hexdigest()


def code_commit(root: Optional[Path] = None) -> Dict[str, Any]:
    """HEAD of the checkout running the code, and whether research code has local edits."""
    root = root or repo_root()

    def git(*args: str) -> str:
        try:
            return subprocess.run(
                ["git", *args], cwd=root, capture_output=True, text=True, timeout=10
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    commit = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain", "--", "alpha_research", "core"))
    return {"commit": commit or None, "dirty": dirty}


@dataclass
class Entry:
    stage: str
    name: str
    path: str  # relative to the stages directory
    kind: str  # frame | series | json
    sha256: str
    shape: Optional[List[int]] = None
    first: Optional[str] = None
    last: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


class StageStore:
    """Read and write the ``stages/`` directory of one run."""

    def __init__(self, run_dir: Path, name: str = "stages"):
        self.run_dir = Path(run_dir)
        self.dir = self.run_dir / name  # "stages" = the record; "stages_vN" = a re-run

    # -- writing ---------------------------------------------------------
    def put(self, stage: str, name: str, obj: Any) -> Entry:
        if stage not in STAGES:
            raise ValueError(f"unknown stage '{stage}'; stages are {STAGES}")
        folder = self.dir / stage
        folder.mkdir(parents=True, exist_ok=True)
        if isinstance(obj, (pd.DataFrame, pd.Series)):
            frame = _as_frame(obj)
            rel = f"{stage}/{name}.parquet"
            frame.to_parquet(self.dir / rel)
            idx = frame.index
            dated = isinstance(idx, pd.DatetimeIndex) and len(idx)
            return Entry(
                stage,
                name,
                rel,
                "series" if isinstance(obj, pd.Series) else "frame",
                content_hash(obj),
                shape=list(frame.shape),
                first=str(idx[0].date()) if dated else None,
                last=str(idx[-1].date()) if dated else None,
            )
        rel = f"{stage}/{name}.json"
        (self.dir / rel).write_text(
            json.dumps(obj, indent=2, default=_json_default) + "\n"
        )
        return Entry(
            stage, name, rel, "json", content_hash(json.loads(canonical_json(obj)))
        )

    def write(
        self,
        items: Iterable[Tuple[str, str, Any]],
        *,
        meta: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Replace the stages with ``items`` and write the manifest; returns the fingerprint."""
        if self.dir.exists():
            for old in sorted(self.dir.rglob("*"), reverse=True):
                old.unlink() if old.is_file() else old.rmdir()
        entries = [self.put(stage, name, obj) for stage, name, obj in items]
        fp = fingerprint(meta, entries)
        manifest = {
            **meta,
            "written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "fingerprint": fp,
            "entries": [e.to_dict() for e in entries],
        }
        (self.dir / MANIFEST).write_text(
            json.dumps(manifest, indent=2, default=_json_default) + "\n"
        )
        return fp

    # -- reading ---------------------------------------------------------
    def manifest(self) -> Dict[str, Any]:
        path = self.dir / MANIFEST
        if not path.exists():
            raise FileNotFoundError(f"no saved stages at {self.dir}")
        return json.loads(path.read_text())

    def entries(self, stage: Optional[str] = None) -> List[Dict[str, Any]]:
        return [
            e
            for e in self.manifest()["entries"]
            if stage is None or e["stage"] == stage
        ]

    def entry(self, stage: str, name: str) -> Dict[str, Any]:
        for e in self.entries(stage):
            if e["name"] == name:
                return e
        raise KeyError(f"no saved stage {stage}/{name}")

    def get(self, stage: str, name: str) -> Any:
        e = self.entry(stage, name)
        path = self.dir / e["path"]
        if e["kind"] == "json":
            return json.loads(path.read_text())
        frame = pd.read_parquet(path)
        return frame.iloc[:, 0] if e["kind"] == "series" else frame

    def check(
        self,
        stage: str,
        name: str,
        obj: Any,
        *,
        rtol: float = 1e-9,
        ignore: Iterable[str] = (),
    ) -> str:
        """Assert ``obj`` equals the saved stage; returns a one-line confirmation.

        ``ignore`` names JSON keys that describe the environment rather than the result
        (e.g. which symbols the instrument master knew at replay time). They are compared
        apart: a difference there is reported in the confirmation, never hidden.
        """
        e = self.entry(stage, name)
        if (
            content_hash(
                obj if e["kind"] != "json" else json.loads(canonical_json(obj))
            )
            == e["sha256"]
        ):
            return f"✓ {stage}/{name} matches the saved stage (identical)"
        saved = self.get(stage, name)
        drift: List[str] = []
        try:
            if e["kind"] == "json":
                _assert_json_close(
                    json.loads(canonical_json(obj)),
                    saved,
                    rtol,
                    path=name,
                    ignore=frozenset(ignore),
                    drift=drift,
                )
            else:
                left = _as_frame(obj)
                right = _as_frame(saved)
                pd.testing.assert_frame_equal(
                    left,
                    right,
                    check_dtype=False,
                    check_freq=False,
                    check_names=False,
                    rtol=rtol,
                )
        except AssertionError as exc:
            raise StageMismatch(
                f"{stage}/{name} differs from the saved stage: {exc}"
            ) from None
        note = f"; environment differs at {', '.join(drift)}" if drift else ""
        return f"✓ {stage}/{name} matches the saved stage (within rtol {rtol:g}){note}"


def _assert_json_close(
    a: Any,
    b: Any,
    rtol: float,
    path: str,
    ignore: frozenset = frozenset(),
    drift: Optional[List[str]] = None,
) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            raise AssertionError(f"{path}: keys differ ({sorted(set(a) ^ set(b))})")
        for k in a:
            if k in ignore:
                if a[k] != b[k] and drift is not None:
                    drift.append(f"{path}.{k}")
                continue
            _assert_json_close(a[k], b[k], rtol, f"{path}.{k}", ignore, drift)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise AssertionError(f"{path}: length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _assert_json_close(x, y, rtol, f"{path}[{i}]", ignore, drift)
    elif isinstance(a, float) and isinstance(b, (int, float)):
        if not (np.isnan(a) and np.isnan(b)) and not np.isclose(
            a, b, rtol=rtol, atol=0.0
        ):
            raise AssertionError(f"{path}: {a!r} != {b!r}")
    elif a != b:
        raise AssertionError(f"{path}: {a!r} != {b!r}")


def fingerprint(meta: Dict[str, Any], entries: List[Entry]) -> Dict[str, Any]:
    """The run's identity: spec, clock, code, input data and every stage."""
    data = hashlib.sha256(
        "".join(
            sorted(f"{e.name}:{e.sha256}" for e in entries if e.stage == "01_data")
        ).encode()
    ).hexdigest()
    every = hashlib.sha256(
        "".join(sorted(f"{e.stage}/{e.name}:{e.sha256}" for e in entries)).encode()
    ).hexdigest()
    core = {
        "spec_hash": meta.get("spec_hash"),
        "research_clock": meta.get("research_clock"),
        "code_commit": (meta.get("code") or {}).get("commit"),
        "data_digest": data,
        "stages_digest": every,
    }
    return {
        **core,
        "id": hashlib.sha256(canonical_json(core).encode()).hexdigest()[:16],
    }


__all__ = [
    "STAGES",
    "StageMismatch",
    "StageStore",
    "canonical_json",
    "code_commit",
    "content_hash",
    "fingerprint",
]
