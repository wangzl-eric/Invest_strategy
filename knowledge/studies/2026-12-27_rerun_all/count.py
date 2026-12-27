"""How many recorded tests would fail each gate under today's rules (G311). Counts only, never a test's number.

    python knowledge/studies/2026-12-27_rerun_all/count.py [--out DIR] [--write]

Reads the files of a finished ``rerun-all`` (one JSON per test under ``DIR``, default ``data/rerun_all``).
``--write`` saves ``counts.json`` beside this file, which the page builder reads. Tests built on licensed
prices are counted as tests, and stay out of every count that goes gate by gate: with the named rows beside
it, such a count would tell by subtraction which gates they fail.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent


def load(out: Path) -> List[Dict[str, Any]]:
    rows = []
    for path in sorted(out.glob("*.json")):
        if path.name == "summary.json" or path.name.endswith(".explain.json"):
            continue
        rows.append(json.loads(path.read_text()))
    return rows


def count(rows: List[Dict[str, Any]], kind: str) -> Dict[str, Any]:
    """Gate counts of one kind of test. A test refused before it runs has no gates: counted apart.

    ``judged`` and ``all_gates_pass`` are over every judged test; every count by gate is over
    ``counted_by_gate``, the judged tests that are not on licensed prices.
    """
    rows = [r for r in rows if r["kind"] == kind]
    judged = [r for r in rows if r["columns"]["now"]["status"] == "ok"]
    refused = [r for r in rows if r["columns"]["now"]["status"] == "refused"]
    if len(judged) + len(refused) != len(rows):
        raise ValueError(f"a {kind} test has neither gates nor a refusal")
    vendor = {r["test"] for r in rows if r.get("vendor")}
    passed = sum(not r["columns"]["now"]["failed_gates"] for r in judged)
    failed = {
        r["test"]: r["columns"]["now"]["failed_gates"]
        for r in judged
        if r["test"] not in vendor
    }
    one = {t: g[0] for t, g in failed.items() if len(g) == 1}
    gates = Counter(g for gs in failed.values() for g in gs)
    return {
        "tests": len(rows),
        "judged": len(judged),
        "refused_before_the_test": sorted(r["test"] for r in refused),
        "all_gates_pass": passed,
        "counted_by_gate": len(failed),
        "fail_each_gate": dict(sorted(gates.items(), key=lambda x: (-x[1], x[0]))),
        "by_number_of_gates_failed": {
            str(k): v for k, v in sorted(Counter(map(len, failed.values())).items())
        },
        "fail_exactly_one": len(one),
        "fail_exactly_one_by_gate": dict(sorted(Counter(one.values()).items())),
        "fail_exactly_one_named": dict(sorted(one.items())),
        "licensed_data_tests": len(vendor),
    }


def held_short(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """How many screens and conditional tests have a recorded book that holds an ETF short at any time.
    A fact about the book, not a gate. (A review says the same in its column's ``limits``.)
    """
    out: Dict[str, Any] = {}
    for kind in ("screen", "condition"):
        held = [r.get("not_a_gate_etfs_held_short") for r in rows if r["kind"] == kind]
        if any(n is None for n in held):
            raise ValueError(f"a {kind} test has no count of ETFs held short")
        out[kind] = {"tests": len(held), "with_an_etf_short": sum(n > 0 for n in held)}
    out["screen_and_condition"] = {
        key: out["screen"][key] + out["condition"][key]
        for key in ("tests", "with_an_etf_short")
    }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("data/rerun_all"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = load(args.out)
    if not rows:
        print(f"no finished test under {args.out}")
        return 2
    result = {
        "screen": count(rows, "screen"),
        "condition": count(rows, "condition"),
        "review": count(rows, "review"),
        "etfs_held_short_not_a_gate": held_short(rows),
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.write:
        (HERE / "counts.json").write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
