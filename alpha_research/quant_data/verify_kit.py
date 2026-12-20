"""PASS / WARN / FAIL per check, shared by the verifiers of hand-downloaded datasets (G106).

Each verifier adds one :class:`Check` per test and :func:`finish` prints one line per check, writes the report and
records one ``verify`` event in the data tracker. A check that cannot run (its comparison data are not in the lake)
is SKIP, and SKIP counts as WARN in the overall status: a check that did not run is not a pass. Overall status:
FAIL if any check fails, else WARN if any check warns or was skipped, else PASS. Exit code 1 on FAIL.

Reports go to ``data/verification/<slug>/<run date>/report.{json,md}`` and hold aggregate numbers only, never rows
of a licensed file and never an absolute local path (the repository is public).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from alpha_research.quant_data.connectors.local_files import sha256_file
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetId, DatasetLayer
from alpha_research.quant_data.tracker import record_safely

PASS, WARN, FAIL, SKIP = "PASS", "WARN", "FAIL", "SKIP"
REPO = Path(__file__).resolve().parents[2]


@dataclass
class Check:
    level: str  # SOP level, L0-L7
    name: str
    status: str  # PASS | WARN | FAIL | SKIP
    detail: Any = None

    def line(self) -> str:
        text = json.dumps(self.detail, default=str) if self.detail is not None else ""
        if len(text) > 160:
            text = text[:157] + "..."
        return f"{self.status:<4}  {self.level:<2}  {self.name}  {text}".rstrip()


@dataclass
class Checks:
    dataset: str
    run_date: str
    items: list[Check] = field(default_factory=list)

    def add(self, level: str, name: str, status: str, detail: Any = None) -> Check:
        if status not in (PASS, WARN, FAIL, SKIP):
            raise ValueError(f"unknown status {status!r}")
        check = Check(level, name, status, detail)
        self.items.append(check)
        return check

    def get(self, name: str) -> Optional[Check]:
        return next((c for c in self.items if c.name == name), None)

    @property
    def status(self) -> str:
        seen = {c.status for c in self.items}
        if FAIL in seen:
            return FAIL
        if seen & {WARN, SKIP} or not self.items:
            return WARN
        return PASS

    def counts(self) -> dict[str, int]:
        return {
            s: sum(c.status == s for c in self.items) for s in (PASS, WARN, FAIL, SKIP)
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset": self.dataset,
            "run_date": self.run_date,
            "status": self.status,
            "counts": self.counts(),
            "checks": [asdict(c) for c in self.items],
        }


def band(
    value: Optional[float],
    *,
    pass_at: float,
    warn_at: float,
    higher_is_better: bool = True,
) -> str:
    """PASS when ``value`` reaches ``pass_at``, WARN when it reaches ``warn_at``, else FAIL (None -> SKIP)."""
    if value is None or value != value:  # None or NaN
        return SKIP
    if higher_is_better:
        return PASS if value >= pass_at else WARN if value >= warn_at else FAIL
    return PASS if value <= pass_at else WARN if value <= warn_at else FAIL


def cap(status: str, ceiling: str = WARN) -> str:
    """Never worse than ``ceiling``: for checks that rest on an assumption, so they can only warn."""
    return ceiling if status == FAIL else status


def lineage(
    checks: Checks, *, ds: DatasetId, settings: QuantDataSettings
) -> Optional[dict[str, Any]]:
    """L0: the clean tables come from a successful run, and every raw copy still has its recorded sha256."""
    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ds)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds)
    path = clean_root / "_ingest_manifest.json"
    if not path.exists():
        checks.add("L0", "manifest", FAIL, "no ingest manifest: run the ingest first")
        return None
    manifest = json.loads(path.read_text())
    ok = manifest.get("status") == "success"
    checks.add(
        "L0",
        "manifest",
        PASS if ok else FAIL,
        {
            "status": manifest.get("status"),
            "stamp": manifest.get("request", {}).get("stamp"),
        },
    )
    changed = []
    for entry in manifest.get("files", []):
        copy = raw_root / entry["raw"]
        if not copy.exists() or sha256_file(copy) != entry["sha256"]:
            changed.append(entry["name"])
    checks.add(
        "L0",
        "raw_sha256",
        FAIL if changed or not manifest.get("files") else PASS,
        {"files": len(manifest.get("files", [])), "changed_or_missing": changed[:10]},
    )
    return manifest


def rows_match(checks: Checks, manifest: dict[str, Any], table: str, rows: int) -> None:
    """L0: rows read back from the clean table equal the rows the manifest says were written."""
    want = manifest.get("outputs", {}).get(table, {}).get("rows")
    checks.add(
        "L0",
        f"rows_{table}",
        PASS if want == rows else FAIL,
        {"clean": rows, "manifest": want},
    )


def fred_series(settings: QuantDataSettings, series_id: str) -> pd.Series:
    """One FRED series from our lake by observation date, read-only; empty when the lake does not have it."""
    from alpha_research.quant_data.pipelines.ingest_fred import FRED_ID

    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    path = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=FRED_ID)
        / f"series_id={series_id}"
        / "part-000.parquet"
    )
    if not path.exists():
        return pd.Series(dtype="float64")
    obs = pd.read_parquet(path, columns=["date", "value"])
    return obs.set_index("date")["value"].sort_index().dropna()


def default_out(dataset: str, run_date: str) -> Path:
    return REPO / "data" / "verification" / Path(dataset) / run_date


def write_report(checks: Checks, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    data = checks.to_dict()
    (out / "report.json").write_text(json.dumps(data, indent=2, default=str))
    lines = [
        f"# Verification: `{checks.dataset}` ({checks.run_date})",
        "",
        f"**Status: {checks.status}** ({', '.join(f'{k} {v}' for k, v in data['counts'].items())})",
        "",
        "| Status | Level | Check | Detail |",
        "|---|---|---|---|",
    ]
    for c in checks.items:
        detail = json.dumps(c.detail, default=str) if c.detail is not None else ""
        lines.append(
            f"| {c.status} | {c.level} | `{c.name}` | {detail.replace('|', '/')} |"
        )
    lines += [
        "",
        "SKIP: the comparison data were not in the lake, so the check did not run (counts as WARN).",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines))
    return out / "report.md"


def finish(checks: Checks, *, out: Optional[Path] = None, record: bool = True) -> int:
    """Print one line per check, write the report, record the tracker event; exit code 1 on FAIL."""
    path = write_report(checks, out or default_out(checks.dataset, checks.run_date))
    for c in checks.items:
        print(c.line())
    counts = checks.counts()
    print(
        f"{checks.status}  {checks.dataset}  ({', '.join(f'{k} {v}' for k, v in counts.items())})"
    )
    if record:
        summary = f"{checks.status}: " + ", ".join(
            f"{c.name} {c.status}" for c in checks.items if c.status != PASS
        )
        record_safely(
            "verify",
            checks.dataset,
            summary
            if summary.strip(": ") != checks.status
            else f"{checks.status}: all checks pass",
            status=checks.status,
            ref=str(path),
            details={"counts": counts},
        )
    return 1 if checks.status == FAIL else 0
