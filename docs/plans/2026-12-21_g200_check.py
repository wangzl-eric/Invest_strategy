"""G200: are the old ledger rows untouched, and does each recorded adjusted p still come back?

# 2026-12-21: created by researcher session spare-4 (research lead's goal G200). Reads only.

Run it before and after ``signals ledger-late --write`` on the same database. The two digests and
the replay must not change; only the late rows may be new.

    PYTHONPATH=. python docs/plans/2026-12-21_g200_check.py --db <ledger database>
"""

import argparse
import hashlib
import importlib.util
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
LATE = ("recorded_late", "ran_at", "source_ref")


def rows(db: Path, table: str) -> list:
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as c:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(f"select * from {table} order by id")]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, required=True)
    db = ap.parse_args().db
    spec = importlib.util.spec_from_file_location(
        "g199", HERE / "2026-12-21_g199_unrecorded_trials.py"
    )
    g199 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g199)

    out = {}
    for table in ("signal_ledger", "experiment_ledger"):
        every = rows(db, table)
        old = [r for r in every if not r.get("recorded_late")]
        plain = [{k: v for k, v in r.items() if k not in LATE} for r in old]
        blob = json.dumps(plain, sort_keys=True).encode()
        out[table] = {
            "rows_not_late": len(old),
            "digest_of_their_original_columns": hashlib.sha256(blob).hexdigest(),
            "late": [
                [r["id"], r.get("signal_id") or r["run_id"], r["family"], r["ran_at"]]
                for r in every
                if r.get("recorded_late")
            ],
        }
    recorded = g199.read_rows(db)
    again = g199.replay(recorded, g199.floors())
    gap = (again.bh - recorded.set_index("id").bh_adjusted_p).abs()
    out["replay"] = {"rows": len(recorded), "largest_gap": float(gap.max(skipna=False))}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
