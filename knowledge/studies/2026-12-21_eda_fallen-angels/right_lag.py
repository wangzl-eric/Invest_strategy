"""IDEA-110: the three recorded looks' t at the right Newey-West lag (G225, 2026-12-22, after the lead's review).

``run_look`` passes the horizon in sessions (21) as the Newey-West lag in rows, but the score sits only on month-ends,
so a row is a month and the 21-session returns overlap by about one row: the right lag is 1 month, not 21. This
script recomputes, never records: the same inputs (``p7_looks.inputs``), the same cut at 2021-12-31, the same forward
returns and slope; first at the tool's lag (must reproduce the recorded t), then at lag 1. The recorded ledger rows
stay as they are; the tool is fixed under G238. A one-sided p from the normal, as the tool does; no BH adjustment.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/right_lag.py   # writes results/right_lag.json
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.predictive import cut, forward_returns, look_clock
from knowledge.shared.eda.stats import norm_sf, ols_hac

HERE = Path(__file__).resolve().parent
HORIZON, RIGHT_LAG = 21, 1


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def slope_t(score: pd.Series, ret: pd.Series, lags: int):
    when = look_clock(None)
    s = cut(score.to_frame(ret.name), when).iloc[:, 0]
    f = forward_returns(cut(ret.dropna().to_frame(ret.name), when), HORIZON).iloc[:, 0]
    d = pd.concat([s, f], axis=1).dropna()
    fit = ols_hac(
        d.iloc[:, 1].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 0]]),
        lags=lags,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {"slope": b, "t": b / se, "p_one_sided": float(norm_sf(b / se)), "n": len(d)}


def main():
    pl = _load("idea110_p7", HERE / "p7_looks.py")
    recorded = {
        q["look_id"]: q for q in json.loads((HERE / "p7_looks.json").read_text())
    }
    out = {}
    for lid, (score, ret) in pl.inputs().items():
        tool = slope_t(score, ret, HORIZON)
        right = slope_t(score, ret, RIGHT_LAG)
        assert abs(tool["t"] - recorded[lid]["t"]) < 1e-6, (
            lid,
            tool["t"],
            recorded[lid]["t"],
        )
        out[lid] = {
            "recorded_t": recorded[lid]["t"],
            "tool_lag": HORIZON,
            "right_lag_months": RIGHT_LAG,
            **{f"right_{k}": v for k, v in right.items()},
        }
    (HERE / "results" / "right_lag.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
