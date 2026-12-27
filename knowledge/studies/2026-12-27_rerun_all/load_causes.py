"""The causes file of the G311 rerun, checked, for the page builder: ``load_causes.load()``.

Created 2026-12-28 by Claude (workflow agent, goal G311).

    python knowledge/studies/2026-12-27_rerun_all/load_causes.py      # checks the file, prints one line per cause
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

import yaml

HERE = Path(__file__).resolve().parent
KINDS = ("code", "data_date", "rounding")
CAUSE_KEYS = {"test", "vendor", "kind", "moved", "cause", "proof", "sure"}
OUTCOME_KEYS = {"test", "recorded", "today", "rule", "proof"}
THIRD_KEYS = {"test", "why", "proof"}
#: Tests on licensed exchange prices: no number of them may stand in a committed file.
VENDOR = {
    "commodity_carry_xs_idea053",
    "policy_path_zq_idea050",
    "currency_carry_xs_idea067",
}


def problems(d: Dict[str, Any], counts: Dict[str, Any]) -> List[str]:
    """What is wrong with the causes file, one line each (empty = good)."""
    out: List[str] = []
    if d.get("schema") != "rerun_causes/1":
        out.append("unknown schema")
    for row in d["causes"]:
        if set(row) != CAUSE_KEYS or row["kind"] not in KINDS:
            out.append(f"{row.get('test')}: wrong keys or kind")
        if not isinstance(row["sure"], bool):
            out.append(f"{row['test']}: sure is not true or false")
    for row in d["outcomes"]:
        if set(row) != OUTCOME_KEYS:
            out.append(f"{row.get('test')}: wrong outcome keys")
    for row in d["third_column"]:
        if set(row) != THIRD_KEYS:
            out.append(f"{row.get('test')}: wrong third-column keys")
    listed = [t for part in d["came_back"].values() for t in part]
    moved = [row["test"] for row in d["causes"]]
    every = listed + moved
    if len(every) != len(set(every)):
        out.append("a test is listed twice")
    total = sum(counts[k]["tests"] for k in ("screen", "condition", "review"))
    if len(every) != total:
        out.append(f"{len(every)} tests listed, the run has {total}")
    for row in d["causes"] + d["outcomes"] + d["third_column"]:
        text = " ".join(str(v) for k, v in row.items() if k != "test")
        if row["test"] in VENDOR and re.search(r"\d", text):
            out.append(f"{row['test']}: a number of a test on licensed prices")
    if len(d["lessons"]) > 3:
        out.append("more than three lessons")
    return out


def load(folder: Path = HERE) -> Dict[str, Any]:
    """The causes with the gate counts under ``counts``; refuses a file with a problem."""
    d = yaml.safe_load((folder / "causes.yaml").read_text())
    d["counts"] = json.loads((folder / "counts.json").read_text())
    bad = problems(d, d["counts"])
    if bad:
        raise ValueError("causes.yaml: " + "; ".join(bad))
    return d


if __name__ == "__main__":
    data = load()
    for item in data["causes"]:
        print(
            item["test"], "|", item["kind"], "|", "sure" if item["sure"] else "not sure"
        )
    print(f"{sum(map(len, data['came_back'].values()))} tests gave every number back")
