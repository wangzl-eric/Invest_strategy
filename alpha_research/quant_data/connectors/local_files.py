"""Files downloaded by hand, read from a local folder and written to the lake (G106).

This module has no network code. A source's connector parses its files; this module finds them in the inbox,
copies them into the raw layer exactly as received, writes the clean tables and keeps the lineage (manifest,
meta-DB run, data-tracker event).

Folder convention (all inside the lake, which git ignores):

  {lake}/inbox/{source}/...                                    files as downloaded; sub-folders are fine
  {lake}/raw/{provider}/{kind}/{universe}/{freq}/{stamp}/...   the same files, copied at ingest, never changed
  {lake}/raw/{provider}/{kind}/{universe}/{freq}/_manifests/{stamp}.json   every run, success or failure
  {lake}/clean/{provider}/{kind}/{universe}/{freq}/table={table}/[{key}={value}/]part-000.parquet
  {lake}/clean/{provider}/{kind}/{universe}/{freq}/_ingest_manifest.json   the run the clean tables come from
  {lake}/clean/{provider}/{kind}/{universe}/{freq}/_superseded/{stamp}/table={table}/   tables a later run replaced

A run parses and checks every file before it writes anything, so a failed run leaves raw and clean as they were:
its manifest goes only to ``raw/.../_manifests/`` and the data tracker. Nothing is deleted: a table that a new run
replaces moves to ``_superseded/`` (the leading underscore keeps it out of :func:`lake.datasets`).
"""

from __future__ import annotations

import fnmatch
import hashlib
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

import pandas as pd

from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.meta_db import get_meta_db_context, init_meta_db
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.registry import (
    finish_ingestion_run,
    register_dataset_version,
    start_ingestion_run,
)
from alpha_research.quant_data.spec import DatasetId, DatasetLayer
from alpha_research.quant_data.tracker import record_ingest

INBOX = "inbox"
SUPERSEDED = "_superseded"
MISSING_TEXT = ("", "nan", "NaN", "NA", "N/A", "null")


@dataclass
class ParsedDrop:
    """What a source's parser hands back: the clean tables and the files they came from."""

    tables: dict[str, pd.DataFrame]
    files: list[Path]
    #: table -> column written as ``{column}={value}/`` folders (the column leaves the file, as in the rest of the lake)
    partition: dict[str, str] = field(default_factory=dict)
    #: table -> date column used for the ``sessions`` range in the manifest
    time_col: dict[str, str] = field(default_factory=dict)
    #: counts for a person to read; a non-zero count is not a failure
    anomalies: dict[str, int] = field(default_factory=dict)
    #: anything else worth keeping in the manifest (skipped files and sheets)
    notes: dict[str, Any] = field(default_factory=dict)


def inbox(settings: QuantDataSettings, source: str) -> Path:
    """The folder the owner or the lead fills by hand: ``{lake}/inbox/{source}/``."""
    return Path(settings.data_lake_root) / INBOX / source


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_files(root: Path, patterns: Sequence[str]) -> list[Path]:
    """Files under ``root`` (any depth) whose name matches a glob pattern, case-insensitive.

    Hidden files and folders (a leading dot, e.g. ``.DS_Store``, ``.git``) are skipped.
    """
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(
            f"no folder {root.name!r} to read: put the files in it first"
        )
    wanted = [p.lower() for p in patterns]
    found = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or any(part.startswith(".") for part in rel.parts):
            continue
        if any(fnmatch.fnmatch(path.name.lower(), pat) for pat in wanted):
            found.append(path)
    return found


def normalised_stem(path: Path) -> str:
    """``Betting-Against-Beta-Equity-Factors-Monthly (1).xlsx`` -> ``bettingagainstbetaequityfactorsmonthly``.

    A browser's `` (1)`` suffix for a second download of the same name is dropped.
    """
    stem = re.sub(r"\s*\(\d+\)$", "", Path(path).stem.strip())
    return re.sub(r"[^a-z0-9]", "", stem.lower())


def numbers(text: pd.Series, where: str) -> pd.Series:
    """Floats from text; blank and ``nan``-like cells are missing, anything else that is not a number raises."""
    txt = text.astype("string").str.strip()
    empty = txt.isna() | txt.isin(MISSING_TEXT)
    value = pd.to_numeric(txt.where(~empty), errors="coerce")
    bad = value.isna() & ~empty
    if bad.any():
        raise ValueError(
            f"{where}: {int(bad.sum())} cells are not numbers, first {txt[bad].iloc[0]!r}"
        )
    return value.astype("float64")


def dates(text: pd.Series, formats: Sequence[str], where: str) -> pd.Series:
    """Parse with the first format that reads each cell; any cell no format reads raises."""
    txt = text.astype("string").str.strip()
    out = pd.Series(pd.NaT, index=txt.index, dtype="datetime64[ns]")
    for fmt in formats:
        todo = out.isna()
        if not todo.any():
            break
        out[todo] = pd.to_datetime(txt[todo], format=fmt, errors="coerce")
    if out.isna().any():
        raise ValueError(
            f"{where}: {int(out.isna().sum())} dates in none of {list(formats)}, "
            f"first {txt[out.isna()].iloc[0]!r}"
        )
    return out


def _shown(path: Path, base: Path) -> str:
    """A path for manifests and reports: relative to ``base`` when inside it, else the folder name only."""
    try:
        return str(Path(path).resolve().relative_to(Path(base).resolve()))
    except ValueError:
        return Path(path).name


def write_tables(clean_root: Path, drop: ParsedDrop, stamp: str) -> dict[str, Any]:
    """Write every table; a table already there moves to ``_superseded/{stamp}/`` first."""
    outputs: dict[str, Any] = {}
    first, last = [], []
    for name, frame in drop.tables.items():
        target = clean_root / f"table={name}"
        if target.exists():
            keep = clean_root / SUPERSEDED / stamp / target.name
            keep.parent.mkdir(parents=True, exist_ok=True)
            target.rename(keep)
        key = drop.partition.get(name)
        if key:
            for value, part in frame.groupby(key, sort=True):
                out = target / f"{key}={value}"
                out.mkdir(parents=True, exist_ok=True)
                part.drop(columns=key).to_parquet(out / "part-000.parquet", index=False)
        else:
            target.mkdir(parents=True, exist_ok=True)
            frame.to_parquet(target / "part-000.parquet", index=False)
        entry: dict[str, Any] = {"rows": int(len(frame))}
        if key:
            entry[f"{key}s"] = int(frame[key].nunique())
        tcol = drop.time_col.get(name)
        if tcol and len(frame):
            lo, hi = frame[tcol].min(), frame[tcol].max()
            entry["sessions"] = [str(lo.date()), str(hi.date())]
            first.append(lo)
            last.append(hi)
        outputs[name] = entry
    outputs["rows"] = int(sum(len(f) for f in drop.tables.values()))
    if first:
        outputs["sessions"] = [str(min(first).date()), str(max(last).date())]
    return outputs


def run_local_ingest(
    *,
    ds: DatasetId,
    description: str,
    src: Path,
    parse: Callable[[Path], ParsedDrop],
    settings: QuantDataSettings,
    request: Optional[dict[str, Any]] = None,
    stamp: Optional[str] = None,
) -> IngestManifest:
    """Parse ``src`` with ``parse``, then copy the files to raw and write the clean tables.

    Raises on any parse error, after recording the failed run (raw manifest, meta DB, data tracker).
    """
    src = Path(src)
    lake_root = Path(settings.data_lake_root)
    lake = DataLakeConfig(root=lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ds)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds)
    stamp = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest = IngestManifest(
        dataset=ds.slug(),
        request={
            "source_folder": _shown(src, lake_root),
            "stamp": stamp,
            **(request or {}),
        },
    )
    manifest_path = raw_root / "_manifests" / f"{stamp}.json"

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(db, ds=ds, description=description)
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            drop = parse(src)
            if not drop.files:
                raise RuntimeError(f"no {ds.slug()} files in {_shown(src, lake_root)}")
            if not any(len(t) for t in drop.tables.values()):
                raise RuntimeError(f"the {ds.slug()} files hold no rows")
            for path in drop.files:
                name = _shown(path, src)
                manifest.files.append(
                    {
                        "name": name,
                        "raw": f"{stamp}/{name}",
                        "sha256": sha256_file(path),
                        "bytes": path.stat().st_size,
                    }
                )

            # ---- everything parsed and checked: write
            for path, entry in zip(drop.files, manifest.files):
                dest = raw_root / entry["raw"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dest)
            manifest.outputs = write_tables(clean_root, drop, stamp)
            manifest.anomalies = dict(drop.anomalies)
            manifest.condition = dict(drop.notes)
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
        except Exception as exc:
            manifest.status, manifest.error = "failed", str(exc)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(exc))
            raise
        finally:
            manifest.write(manifest_path)
            if manifest.status == "success":
                manifest_path = manifest.write(clean_root / "_ingest_manifest.json")
            record_ingest(ds.slug(), manifest, manifest_path)
    return manifest


def read_table(
    settings: QuantDataSettings,
    ds: DatasetId,
    table: str,
    *,
    key: Optional[str] = None,
    values: Optional[Sequence[str]] = None,
) -> pd.DataFrame:
    """One clean table; with ``key``, the partition column is put back (as text), optionally only ``values``."""
    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    root = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds) / f"table={table}"
    )
    if not root.exists():
        return pd.DataFrame()
    if key is None:
        return pd.read_parquet(root / "part-000.parquet")
    wanted = None if values is None else {str(v) for v in values}
    frames = []
    for folder in sorted(root.glob(f"{key}=*")):
        value = folder.name.split("=", 1)[1]
        if wanted is not None and value not in wanted:
            continue
        part = pd.read_parquet(folder / "part-000.parquet")
        part.insert(0, key, value)
        frames.append(part)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
