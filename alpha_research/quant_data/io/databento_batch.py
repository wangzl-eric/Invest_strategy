"""Verified Databento batch downloads — SOP L0 (docs/guides/data_verification_sop.md).

The Databento SDK only *warns* on a sha256 mismatch. Everything here fails hard
instead, so a corrupt or incomplete download can never reach the lake:

  L0.1 checksum        recompute sha256 + size vs the job's file list (and turn the
                       SDK's checksum warning into an error)
  L0.2 file_coverage   one data file per month of the requested window
  L0.3 record_count    records read == Databento's count (per file or per job)
  L0.4 vendor_condition the job's condition.json (per-date available/degraded/…)
  L0.5 manifest        JSON lineage record written next to the output
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
import time
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

import pandas as pd

log = logging.getLogger(__name__)

_CHECKSUM_WARNING = "failed checksum validation"
_DATA_FILE = re.compile(r"-(\d{8})-(\d{8})\.(?P<schema>[a-z0-9-]+)\.dbn\.zst$")


class IngestIntegrityError(RuntimeError):
    """A download or completeness check failed; nothing may be written."""


def wait_until_done(client, job_id: str, poll_s: int = 30) -> dict[str, Any]:
    while True:
        details = client.batch.get_job_details(job_id)
        state = details["state"]
        if state == "done":
            return details
        if state == "expired":
            raise IngestIntegrityError(f"batch job {job_id} expired before download")
        log.info("job %s: %s (%s%%)", job_id, state, details.get("progress"))
        time.sleep(poll_s)


def job_files(client, job_id: str) -> dict[str, dict[str, Any]]:
    """{filename: {"size": int, "hash": "sha256:..."}} for every file in the job."""
    return {
        f["filename"]: {"size": f["size"], "hash": f["hash"]}
        for f in client.batch.list_files(job_id)
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fd:
        while chunk := fd.read(32_000_000):
            h.update(chunk)
    return h.hexdigest()


def _verify_local(path: Path, expected: dict[str, Any]) -> str:
    algo, _, want = expected["hash"].partition(":")
    if algo != "sha256":
        raise IngestIntegrityError(f"{path.name}: unsupported hash algorithm {algo!r}")
    size = path.stat().st_size
    if size != expected["size"]:
        raise IngestIntegrityError(
            f"{path.name}: size {size} != expected {expected['size']}"
        )
    got = sha256_file(path)
    if got != want:
        raise IngestIntegrityError(f"{path.name}: sha256 mismatch")
    return got


def download_verified(
    client,
    job_id: str,
    out_dir: Path,
    filenames: Optional[list[str]] = None,
    files: Optional[dict[str, dict[str, Any]]] = None,
) -> dict[str, Path]:
    """Download (or reuse verified local copies of) job files; L0.1.

    Returns {filename: path}. A local file is reused only if its size and
    sha256 match the job's file list; otherwise it is re-downloaded.
    """
    files = files or job_files(client, job_id)
    wanted = filenames or list(files)
    out: dict[str, Path] = {}
    for name in wanted:
        if name not in files:
            raise IngestIntegrityError(f"{name} not in job {job_id}")
        local = Path(out_dir) / job_id / name
        if local.exists():
            try:
                _verify_local(local, files[name])
                out[name] = local
                continue
            except IngestIntegrityError:
                local.unlink()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            paths = client.batch.download(
                job_id, output_dir=out_dir, filename_to_download=name
            )
        for w in caught:
            if _CHECKSUM_WARNING in str(w.message):
                raise IngestIntegrityError(
                    f"{name}: SDK checksum validation failed ({w.message})"
                )
        if not paths:
            raise IngestIntegrityError(f"{name}: download returned no file")
        _verify_local(paths[0], files[name])
        out[name] = paths[0]
    return out


def data_files_by_month(files: dict[str, Any], schema: str) -> dict[str, str]:
    """{'YYYY-MM': filename} for the job's monthly data files of ``schema``."""
    out = {}
    for name in files:
        m = _DATA_FILE.search(name)
        if m and m["schema"] == schema:
            out[f"{m[1][:4]}-{m[1][4:6]}"] = name
    return out


def file_window(filename: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """[start, end) UTC window covered by a monthly data file name."""
    m = _DATA_FILE.search(filename)
    if not m:
        raise ValueError(f"not a data file: {filename}")
    start = pd.Timestamp(m[1], tz="UTC")
    end = pd.Timestamp(m[2], tz="UTC") + pd.Timedelta(days=1)
    return start, end


def expected_months(start: str, end: str) -> list[str]:
    """Months intersecting [start, end)."""
    s = pd.Timestamp(start)
    e = pd.Timestamp(end) - pd.Timedelta(nanoseconds=1)
    return [p.strftime("%Y-%m") for p in pd.period_range(s, e, freq="M")]


def check_file_coverage(
    by_month: dict[str, str],
    start: str,
    end: str,
    what: str,
    allow_leading_gap: bool = False,
    allowed_gaps: Iterable[str] = (),
) -> list[str]:
    """L0.2: one data file per month in the window.

    With ``allow_leading_gap`` the months before the first data file are accepted
    (product inception: EW3 options only exist from 2016) and returned so the
    caller can record them. Later gaps fail unless listed in ``allowed_gaps`` —
    months the caller has proven empty (see ``interior_gaps``).
    """
    months = expected_months(start, end)
    missing = sorted(set(months) - set(by_month) - set(allowed_gaps))
    leading: list[str] = []
    if allow_leading_gap and by_month:
        first = min(by_month)
        leading = [m for m in missing if m < first]
        missing = [m for m in missing if m >= first]
    if missing or not by_month:
        raise IngestIntegrityError(
            f"{what}: {len(missing) or len(months)} month file(s) missing: {missing[:12]}"
        )
    return leading


def interior_gaps(by_month: dict[str, str], start: str, end: str) -> list[str]:
    """Months without a file after the first data month (candidates for proof)."""
    if not by_month:
        return []
    first = min(by_month)
    return [m for m in expected_months(start, end) if m > first and m not in by_month]


def check_record_count(expected: int, got: int, what: str) -> None:
    """L0.3."""
    if int(expected) != int(got):
        raise IngestIntegrityError(
            f"{what}: read {got} records, Databento reports {expected}"
        )


def summarize_condition(conditions: list[dict[str, Any]]) -> dict[str, Any]:
    """L0.4: counts per condition + the non-available dates."""
    df = pd.DataFrame(conditions)
    if df.empty:
        return {"counts": {}, "not_available": []}
    bad = df[df["condition"] != "available"]
    return {
        "counts": df["condition"].value_counts().to_dict(),
        "not_available": bad.to_dict("records"),
    }


def fetch_condition(
    client, job_id: str, out_dir: Path, files: dict[str, Any]
) -> list[dict[str, Any]]:
    if "condition.json" not in files:
        return []
    path = download_verified(client, job_id, out_dir, ["condition.json"], files)[
        "condition.json"
    ]
    return json.loads(Path(path).read_text())


def code_version() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[3]
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=root,
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
    except OSError:
        sha, dirty = "", True
    try:
        import databento

        sdk = databento.__version__
    except ImportError:
        sdk = ""
    return {
        "git_sha": sha,
        "git_dirty": dirty,
        "databento_sdk": sdk,
        "pandas": pd.__version__,
    }


@dataclass
class IngestManifest:
    """L0.5 lineage record for one ingest run."""

    dataset: str
    request: dict[str, Any]
    jobs: dict[str, str] = field(default_factory=dict)
    files: list[dict[str, Any]] = field(default_factory=list)
    record_counts: dict[str, dict[str, int]] = field(default_factory=dict)
    condition: dict[str, Any] = field(default_factory=dict)
    outputs: dict[str, Any] = field(default_factory=dict)
    anomalies: dict[str, int] = field(default_factory=dict)
    status: str = "started"
    error: str = ""
    code: dict[str, Any] = field(default_factory=code_version)
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    finished_at: str = ""

    def add_file(
        self,
        job_id: str,
        name: str,
        meta: dict[str, Any],
        n_records: Optional[int] = None,
    ) -> None:
        self.files.append(
            {"job_id": job_id, "filename": name, **meta, "n_records": n_records}
        )

    def write(self, path: Path) -> Path:
        self.finished_at = datetime.now(timezone.utc).isoformat()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.__dict__, indent=2, default=str))
        return path
