"""IDEA-069 EDA: the two declared P7 looks (eda_plan.md §4), each run once, training data only (to 2021-12-31),
then the recorded P7-1 series taken apart once by sub-period (amendment item 4). No other read of a later return.

2026-12-22: researcher session rf-team-g160-bond-state (G269).
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea069_calendar_seasonality/run_looks.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from knowledge.shared.eda.predictive import forward_returns
from knowledge.shared.eda.stats import mean_nw, row_spearman

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea069_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)

PERIODS = (("2005", "2012"), ("2013", "2016"), ("2017", "2021"))

if __name__ == "__main__":
    ctx = checks.build_context()
    countries = checks.season.COUNTRY
    inputs = {
        "P7-1": (ctx.s["Z"], ctx.ret),
        "P7-2": (ctx.s["Z"][countries], ctx.ret[countries]),
    }
    for look_id, (score, ret) in inputs.items():
        r = checks.run_once(look_id, score, ret)
        print(look_id, {k: v for k, v in checks._nums(r).items()})

    end = checks.TRAIN_END
    ic = row_spearman(
        ctx.s["Z"].loc[:end], forward_returns(ctx.ret.loc[:end], checks.HORIZON)
    ).dropna()
    rec = checks.recorded("P7-1")
    assert (
        abs(ic.mean() - rec["ic_mean"]) < 1e-12 and len(ic) == rec["n"]
    ), "not the recorded series"
    split = {f"{a}-{b}": mean_nw(ic.loc[a:b], lags=rec["nw_lag"]) for a, b in PERIODS}
    (HERE / "p7_split.json").write_text(json.dumps(split, indent=2) + "\n")
    print(
        {k: (round(v["mean"], 4), round(v["t"], 2), v["n"]) for k, v in split.items()}
    )
