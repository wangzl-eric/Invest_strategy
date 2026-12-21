"""IDEA-113 EDA: the declared P7 looks (eda_plan.md §5), each run once, training data only (to 2021-12-31).

2026-12-22: written by researcher session rf-team-g160-bond-state (G231), after the plan's amendment §3a was
committed (0edf8cc7) and before any return was read.

- P7-1: the mean monthly edge (overnight book at equal vol net of 0.5 bp a side, minus the all-day hold, both in
  excess of cash), 1993-02 to 2009-12, NW lag 1. The statistic is swapped for that call only: it reads the monthly
  edge passed as the returns frame (row = month end), not forward_returns.
- P7-2: the same, 2010-01 to 2021-12 (seen data, plan §0).
- Years the amended open_print_quality drops are left out; a look runs only with at least 10 years left.

Usage (repo root): python knowledge/studies/2026-12-21_eda_overnight-sp/run_looks.py [--plumbing]
"""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from knowledge.shared.eda import predictive
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw

RECORD = "--plumbing" not in sys.argv
HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
_spec = importlib.util.spec_from_file_location("idea113_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
odata = checks.odata


@contextmanager
def swapped(stat_fn):
    orig = predictive.statistic
    predictive.statistic = stat_fn
    try:
        yield
    finally:
        predictive.statistic = orig


def mean_stat(look, score, returns):
    s = returns.iloc[:, 0].dropna()
    r = mean_nw(s, lags=1)
    return {"ic_mean": r["mean"], "mean": r["mean"], "t": r["t"], "n": r["n"]}


def _look(look_id: str) -> Look:
    return Look(
        card="IDEA-113",
        look_id=look_id,
        family="flow_positioning",
        evidence_tier="novel",
        horizon=21,
        question=declared_looks(PLAN)[look_id],
        scope="time_series",
    )


def _run(look_id, m):
    score = pd.DataFrame({"s": 1.0}, index=m.index)
    try:
        with swapped(mean_stat):
            return run_look(
                _look(look_id),
                score,
                pd.DataFrame({"r": m}),
                plan_path=PLAN,
                record=RECORD,
            )
    except LookRefused as exc:
        if "already" not in str(exc):
            raise
        return [
            r
            for r in json.loads(checks.LOOKS_FILE.read_text())
            if r.get("look_id") == look_id
        ][-1]


def nw(x: pd.Series) -> dict:
    r = mean_nw(x.dropna(), lags=1)
    return {
        "mean_month": float(r["mean"]),
        "t": float(r["t"]),
        "n": int(r["n"]),
        "pct_yr": float(1200 * r["mean"]),
    }


def main() -> None:
    ctx = checks.build_context()
    b = ctx.b
    cols = ["edge_gross", "edge_1x", "edge_floor", "edge_beta1_1x"]
    mon = odata.monthly(b, cols)
    w1 = mon.loc["1993-02":"2009-12"]
    w2 = mon.loc["2010-01":"2021-12"]
    yrs1, yrs2 = w1.index.year.nunique(), w2.index.year.nunique()
    print(
        f"dropped years {ctx.dropped}; P7-1 months {len(w1)} ({yrs1} years), P7-2 months {len(w2)} ({yrs2} years); first edge session {b.index[0].date()}"
    )
    if not RECORD:
        return
    res = {}
    if yrs1 >= 10:
        res["P7-1"] = _run("P7-1", w1["edge_1x"])
    if yrs2 >= 10:
        res["P7-2"] = _run("P7-2", w2["edge_1x"])
    checks.LOOKS_FILE.write_text(
        json.dumps(list(res.values()), indent=1, default=str) + "\n"
    )

    det = {
        "p7_1": {
            "gross": nw(w1["edge_gross"]),
            "net_1x": nw(w1["edge_1x"]),
            "floor_2bp": nw(w1["edge_floor"]),
            "equal_beta_1x": nw(w1["edge_beta1_1x"]),
            "to_1999": nw(w1.loc[:"1999-12", "edge_1x"]),
            "from_2000": nw(w1.loc["2000-01":, "edge_1x"]),
        },
        "p7_2": {
            "gross": nw(w2["edge_gross"]),
            "net_1x": nw(w2["edge_1x"]),
            "floor_2bp": nw(w2["edge_floor"]),
            "equal_beta_1x": nw(w2["edge_beta1_1x"]),
            "without_2020": nw(w2.loc[w2.index.year != 2020, "edge_1x"]),
        },
        "w_mean": {
            "p7_1": float(b.loc["1993":"2009", "w"].mean()),
            "p7_2": float(b.loc["2010":"2021", "w"].mean()),
        },
        "w_capped_share": float((b.loc[:"2021", "w"] >= odata.CAP - 1e-9).mean()),
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "p7_detail.json").write_text(json.dumps(det, indent=1) + "\n")
    for k, v in res.items():
        print(
            k,
            {
                kk: v.get(kk)
                for kk in ("mean", "t", "n", "p_value", "bh_adjusted_p", "ledger_id")
            },
        )
    print(json.dumps(det, indent=1))


if __name__ == "__main__":
    main()
