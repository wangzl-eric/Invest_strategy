# 2026-12-21: created by researcher session rf-team-g160-bond-state (lead goal G193).
"""Every recorded spec, pre-check, prior and verdict, as the code reads them: written before the change, compared after.

    python docs/plans/2026-12-21_g193_recorded_unchanged.py write [LEDGER_DB]     # before the change
    python docs/plans/2026-12-21_g193_recorded_unchanged.py compare [LEDGER_DB]   # after; exit 1 on any difference

Only the table ``signal_ledger`` of the database is read, read-only.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import yaml

from alpha_research.signals import precheck as pc

ROOT = Path(__file__).resolve().parents[2]
SAVED = Path(__file__).with_suffix(".json")
RESEARCH = ROOT / "alpha_research/research"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(db: str | None) -> dict:
    out: dict = {
        "specs": {},
        "manifests": {},
        "prechecks": {},
        "priors": {},
        "ledger": {},
    }
    for name in ("signal.yaml", "condition.yaml"):
        for path in sorted(RESEARCH.rglob(name)):
            spec = pc.load_spec(path)
            rel = str(path.relative_to(ROOT))
            out["specs"][rel] = {"hash": spec.spec_hash(), "file": sha(path)}
            if pc.precheck_path(path).exists():
                found = pc.load_precheck(pc.precheck_path(path))
                out["prechecks"][rel] = {
                    "file": sha(pc.precheck_path(path)),
                    "status": found.status,
                    "holds": [f.item for f in found.holds],
                    "clears_the_spec_now": pc.describe(path).startswith("CLEAR"),
                }
    from alpha_research.backtests.strategies.manifest import load_manifest

    for path in sorted((RESEARCH / "pool").rglob("manifest.yaml")):
        rel = str(path.relative_to(ROOT))
        out["manifests"][rel] = {
            "parsed": hashlib.sha256(
                load_manifest(path).model_dump_json().encode()
            ).hexdigest(),
            "gate_rules": (yaml.safe_load(path.read_text()) or {}).get("gate_rules"),
            "file": sha(path),
        }
    for path in sorted(ROOT.glob("alpha_research/research/**/prior.json")):
        out["priors"][str(path.relative_to(ROOT))] = sha(path)
    if db:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        for row in con.execute(
            "select id, signal_id, spec_hash, verdict, p_value from signal_ledger order by id"
        ):
            out["ledger"][str(row[0])] = list(row[1:])
        con.close()
    return out


def main(argv: list[str]) -> int:
    mode, db = argv[0], (argv[1] if len(argv) > 1 else None)
    now = snapshot(db)
    counts = ", ".join(f"{k} {len(v)}" for k, v in now.items())
    if mode == "write":
        SAVED.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
        print("saved:", counts)
        return 0
    before = json.loads(SAVED.read_text())
    if not db:
        before["ledger"] = {}
    bad = [
        f"{part}: {key}"
        for part in before
        for key in sorted(set(before[part]) | set(now[part]))
        if before[part].get(key) != now[part].get(key)
    ]
    print("\n".join(bad) if bad else f"identical: {counts}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
