"""Compare the two restored PASS run folders, and the dry run's files moved aside, with files.csv (G4, 2026-12-13)."""

import csv
import hashlib
import sys
from pathlib import Path

from alpha_research.signals.store import DRY_DIR, signal_runs_root

root, bad, n = signal_runs_root(), [], 0
with (Path(__file__).parent / "files.csv").open() as fh:
    rows = list(csv.DictReader(fh))
for row in rows:
    (folder,) = (
        p for p in (root / row["run"]).iterdir() if p.is_dir()
    )  # one recorded spec hash
    aside = root / DRY_DIR / row["run"] / f"{folder.name}-dryrun-20261130"
    want = {folder / row["file"]: row["sha256_after_recorded_run"]}
    if row["what_happened"] == "replaced":
        want[aside / row["file"]] = row["sha256_before_dry_run_of_2026_11_30"]
    for path, sha in want.items():
        n += 1
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            bad.append(str(path.relative_to(root)))
print(f"{n - len(bad)} of {n} files match", *bad, sep="\n  ")
sys.exit(bool(bad))
