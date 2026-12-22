"""IDEA-111: the recorded looks at the right Newey-West lag, and how few months carry them (G226, 2026-12-22).

Written after the lead's review; a description of the two recorded looks, never a look and never counted.

1. ``run_look`` passes the horizon in sessions (63) as the Newey-West lag in rows, but the score sits only on
   month-ends, so a row is a month and the 63-session returns overlap the next two or three rows: the right lag is 3
   months. Same inputs (``p7_looks.inputs``), same cut at 2021-12-31, same forward returns; the tool's lag must
   reproduce the recorded t before lag 3 is read.
2. Monthly, by signal month, training only, lag 3: the slope of the next quarter's hedged return (state.py, three
   months summed) on the percentile, (a) all months, (b) without 2009-01..06 and 2020-03, (c) without 2008-07..2009-06
   and 2020-03, (d) with the same quarter's SPY excess return held fixed.
3. The short window: how many month-ends before 2003-01 have a percentile on fewer than 120 previous month-ends, and
   how many of them are wide.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_credit-cycle/right_lag.py   # writes results/right_lag.json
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
HORIZON, RIGHT_LAG = 63, 3


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def P(s):
    return pd.Period(s, "M")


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


def monthly(d: pd.DataFrame, cols, drop=()):
    keep = np.ones(len(d), bool)
    for a, b in drop:
        keep &= ~((d.index >= P(a)) & (d.index <= P(b)))
    x = d[keep].dropna(subset=["f"] + list(cols))
    fit = ols_hac(
        x["f"].to_numpy(),
        np.column_stack([np.ones(len(x))] + [x[c].to_numpy() for c in cols]),
        lags=RIGHT_LAG,
    )
    return {
        "slope": float(fit["beta"][1]),
        "t": float(fit["beta"][1] / fit["se"][1]),
        "n": int(len(x)),
    }


def main():
    st = _load("idea111_state", HERE / "state.py")
    ck = _load("idea111_checks", HERE / "checks.py")
    pl = _load("idea111_p7", HERE / "p7_looks.py")
    recorded = {
        q["look_id"]: q for q in json.loads((HERE / "p7_looks.json").read_text())
    }
    out = {"looks": {}, "few_months": {}}
    for lid, (score, ret) in pl.inputs().items():
        tool = slope_t(score, ret, HORIZON)
        assert abs(tool["t"] - recorded[lid]["t"]) < 1e-6, (
            lid,
            tool["t"],
            recorded[lid]["t"],
        )
        right = slope_t(score, ret, RIGHT_LAG)
        out["looks"][lid] = {
            "recorded_t": recorded[lid]["t"],
            "tool_lag": HORIZON,
            "right_lag_months": RIGHT_LAG,
            **{f"right_{k}": v for k, v in right.items()},
        }
    m, _ = st.read()
    tr = m[m.index <= P("2021-12")]
    for k, start in (("LQD", "2002-08"), ("HYG", "2007-05")):
        d = pd.DataFrame(
            {"p": tr["p"], "f": ck.fwd3(tr[f"h_{k}"]), "spy": ck.fwd3(tr["x_SPY"])}
        )
        d = d[d.index >= P(start)]
        out["few_months"][k] = {
            "all": monthly(d, ["p"]),
            "without_2009-01..06_and_2020-03": monthly(
                d, ["p"], [("2009-01", "2009-06"), ("2020-03", "2020-03")]
            ),
            "without_2008-07..2009-06_and_2020-03": monthly(
                d, ["p"], [("2008-07", "2009-06"), ("2020-03", "2020-03")]
            ),
            "same_quarter_SPY_held_fixed": monthly(d, ["p", "spy"]),
        }
    pp = m["p"]
    have = pp.dropna()
    short = have[have.index < P("2003-01")]
    n_prev = {str(i): int(min(120, (i - P("1993-01")).n)) for i in short.index}
    wide_short = [str(i) for i in short.index if short[i] >= st.WIDE]
    out["short_window"] = {
        "months_with_fewer_than_120": int(len(short)),
        "first": str(short.index.min()),
        "last": str(short.index.max()),
        "previous_month_ends_range": [min(n_prev.values()), max(n_prev.values())],
        "wide_months_on_short_window": wide_short,
        "wide_on_short_window_in_P7-1_sample": [
            w for w in wide_short if P(w) >= P("2002-08")
        ],
        "wide_2002_03_full_window": [
            str(i)
            for i in have.index
            if P("2003-01") <= i <= P("2003-12") and have[i] >= st.WIDE
        ],
    }
    (HERE / "results" / "right_lag.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
