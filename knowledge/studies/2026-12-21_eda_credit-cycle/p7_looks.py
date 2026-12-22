"""IDEA-111's counted P7 looks (eda_plan.md §5), recorded once each through ``run_look`` (G226, 2026-12-22).

P7-1 and P7-2 only. P7-3 (the run-trace state) is not run and not counted: it needs ICI weekly flows and iShares daily
NAV, which are not in the lake (lead, 2026-12-22). ``run_look`` cuts the score and the returns at 2021-12-31 (DX52).

Score: BAA10Y's 10-year percentile p_t (state.py) on the last trading day of each month; other days blank.
Returns: the daily duration-hedged excess return x^k - beta^k_I x^IEF (x over bills, DTB3; beta from state.py, fit to
2021-12); forward 63 sessions, compounded by ``run_look``.

- P7-1: hedged LQD, month ends 2002-08 to 2021-11.
- P7-2: hedged HYG, month ends 2007-05 to 2021-11.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_credit-cycle/p7_looks.py --record   # the one run
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-111", "credit", "novel", 63
QUESTIONS = {
    "P7-1": "does p_t (BAA10Y's 10-year percentile) predict hedged LQD over the next quarter, 2002-08 to 2021-11, "
    "horizon 63 sessions, time_series",
    "P7-2": "does p_t predict hedged HYG over the next quarter, 2007-05 to 2021-11, horizon 63 sessions, time_series",
}
STARTS = {"P7-1": ("LQD", "2002-08"), "P7-2": ("HYG", "2007-05")}


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def inputs():
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    st = _load("idea111_state", HERE / "state.py")
    frame, fits = st.read()
    panel = load_etf_panel(
        ["LQD", "HYG", "IEF"], start="2002-07-01", clock="2021-12-31"
    )
    days = panel["close"].index
    cash = load_cash(days, clock="2021-12-31")
    x = panel["ret"].sub(cash, axis=0)
    me = pd.Series(days, index=days).groupby(days.to_period("M")).max()
    out = {}
    for lid, (k, start) in STARTS.items():
        sel = me[
            (me.index >= pd.Period(start, "M"))
            & (me.index <= pd.Period("2021-11", "M"))
        ]
        score = pd.Series(np.nan, index=days)
        score.loc[pd.DatetimeIndex(sel.to_numpy())] = (
            frame["p"].reindex(sel.index).to_numpy()
        )
        hedged = (x[k] - fits[k]["beta_IEF"] * x["IEF"]).rename(f"hedged_{k}")
        out[lid] = (score.rename(hedged.name), hedged)
    return out


def main(argv=None) -> int:
    from knowledge.shared.eda.predictive import Look, run_look

    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    if not a.record:
        print("nothing run: pass --record for the one recorded run")
        return 0
    data = inputs()
    for lid in ("P7-1", "P7-2"):
        score, ret = data[lid]
        look = Look(
            CARD, lid, FAMILY, TIER, HORIZON, QUESTIONS[lid], scope="time_series"
        )
        res = run_look(look, score.to_frame(), ret.dropna().to_frame(), plan_path=PLAN)
        keys = (
            "look_id",
            "slope",
            "t",
            "n",
            "ic_mean",
            "p_value",
            "bh_adjusted_p",
            "ledger_id",
        )
        print(json.dumps({k: res.get(k) for k in keys}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
