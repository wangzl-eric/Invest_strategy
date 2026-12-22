"""IDEA-068 EDA: the two declared P7 looks (eda_plan.md §4), each run once, training data only (to 2021-12-31).

2026-12-22: researcher session rf-team-g160-bond-state (G266).

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-02_eda_idea068_linked_baskets/run_looks.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea068_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)

if __name__ == "__main__":
    m = checks.linked.load()
    for look_id, score in (("P7-1", m.Z), ("P7-2", checks.linked.less_traded(m))):
        r = checks.run_once(checks._look(look_id), score, m.ret)
        print(
            look_id,
            {
                k: r.get(k)
                for k in (
                    "ic_mean",
                    "t",
                    "n",
                    "p_value",
                    "bh_adjusted_p",
                    "n_family_specs",
                    "research_clock",
                    "ledger_id",
                )
            },
        )
