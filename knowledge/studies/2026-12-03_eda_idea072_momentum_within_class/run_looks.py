"""IDEA-072 EDA: the two declared P7 looks (eda_plan.md §4), each run once, training data only (to 2021-12-31).

2026-12-22: researcher session rf-team-g160-bond-state (G267). P7-2 is read only if P7-1 is positive.

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-03_eda_idea072_momentum_within_class/run_looks.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea072_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)

KEYS = (
    "ic_mean",
    "t",
    "n",
    "nw_lag",
    "p_value",
    "bh_adjusted_p",
    "n_family_specs",
    "research_clock",
    "ledger_id",
)

if __name__ == "__main__":
    m = checks.within.load()
    first = checks.run_once(checks._look("P7-1"), m.z, m.rel)
    print("P7-1", {k: first.get(k) for k in KEYS})
    if first["ic_mean"] > 0:
        second = checks.run_once(checks._look("P7-2"), m.resid, m.ret)
        print("P7-2", {k: second.get(k) for k in KEYS})
