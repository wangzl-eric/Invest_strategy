"""IDEA-070 EDA: the two declared P7 looks (eda_plan.md §4), each run once, training data only (to 2021-12-31),
then the on-minus-off difference from the two recorded monthly series (amendment item 4). No other read of a later return.

2026-12-23: researcher session rf-team-g160-bond-state (G270).
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/run_looks.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from knowledge.shared.eda.data import train_end
from knowledge.shared.eda.predictive import forward_returns
from knowledge.shared.eda.stats import row_spearman

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea070_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)

if __name__ == "__main__":
    ctx = checks.build_context()
    states = {
        "P7-1": ctx.tab.index[ctx.tab.G == 0],
        "P7-2": ctx.tab.index[ctx.tab.G == 1],
    }
    for look_id, months in states.items():
        r = checks.run_once(look_id, ctx.y.loc[months], ctx.ret)
        print(look_id, checks._nums(r))

    end = train_end()
    series = {}
    for look_id, months in states.items():
        ic = row_spearman(
            ctx.y.loc[months].loc[:end],
            forward_returns(ctx.ret.loc[:end], checks.HORIZON),
        ).dropna()
        rec = checks.recorded(look_id)
        assert (
            abs(ic.mean() - rec["ic_mean"]) < 1e-12 and len(ic) == rec["n"]
        ), f"{look_id}: not the recorded series"
        series[look_id] = ic
    diff = checks.spread.ic_difference(series["P7-2"], series["P7-1"])
    (HERE / "p7_difference.json").write_text(json.dumps(diff, indent=2) + "\n")
    print(diff)
