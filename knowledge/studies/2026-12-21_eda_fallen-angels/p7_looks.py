"""IDEA-110's three counted P7 looks (eda_plan.md §5), recorded once each through ``run_look`` (G225, 2026-12-22).

Run once, after the owner's sign-off of the six credit ETFs (2026-12-22 about 07:53 SGT, relayed by the lead), in the
plan's order P7-1, P7-2, P7-3, each whatever the one before shows. ``run_look`` cuts the score and the returns at
2021-12-31 (DX52).

Score: the last trading day of month t carries the wave clock of month t+1 (+1 in the 24 months after a wave start,
-1 otherwise); other days are blank. Forward return: the next 21 sessions, compounded by ``run_look``.

- P7-1: daily ANGL total return minus HYG's, month ends 2012-04 to 2021-11.
- P7-2: daily ANGL residual after HYG, LQD and IEF, all over bills, with the monthly slopes of ``state.py`` (fit to
  2021-12); the constant is left out, since it moves no slope.
- P7-3: daily FALN total return minus HYG's, month ends 2016-06 to 2021-11 (W2 only).

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/p7_looks.py --record   # the one run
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
CARD, FAMILY, TIER, HORIZON = "IDEA-110", "credit", "novel", 21
QUESTIONS = {
    "P7-1": "is ANGL's total return minus HYG's larger in the 24 months after a downgrade wave, month ends 2012-04 to "
    "2021-11, horizon 21 sessions, time_series",
    "P7-2": "is ANGL's residual after HYG, LQD and IEF (§2, fit to 2021-12) larger in the 24 months after a downgrade "
    "wave, month ends 2012-04 to 2021-11, horizon 21 sessions, time_series",
    "P7-3": "is FALN's total return minus HYG's larger in the 24 months after a downgrade wave, month ends 2016-06 to "
    "2021-11 (W2 only), horizon 21 sessions, time_series",
}


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def month_end_score(
    days: pd.DatetimeIndex, start: str, end: str = "2021-11"
) -> pd.Series:
    st = _load("idea110_state", HERE / "state.py")
    me = pd.Series(days, index=days).groupby(days.to_period("M")).max()
    me = me[(me.index >= pd.Period(start, "M")) & (me.index <= pd.Period(end, "M"))]
    w = st.wave_clock(pd.PeriodIndex(me.index + 1, freq="M"))
    out = pd.Series(np.nan, index=days)
    out.loc[pd.DatetimeIndex(me.to_numpy())] = w.to_numpy()
    return out


def inputs():
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    st = _load("idea110_state", HERE / "state.py")
    _, fits = st.read()
    panel = load_etf_panel(
        ["ANGL", "FALN", "HYG", "LQD", "IEF"], start="2012-04-01", clock="2021-12-31"
    )
    days = panel["close"].index
    r = panel["ret"]
    cash = load_cash(days, clock="2021-12-31")
    x = r.sub(cash, axis=0)
    c = fits["ANGL"]["coef"]
    resid = x["ANGL"] - (
        c["beta_HYG"] * x["HYG"] + c["beta_LQD"] * x["LQD"] + c["beta_IEF"] * x["IEF"]
    )
    return {
        "P7-1": (
            month_end_score(days, "2012-04"),
            (r["ANGL"] - r["HYG"]).rename("ANGL_minus_HYG"),
        ),
        "P7-2": (month_end_score(days, "2012-04"), resid.rename("ANGL_resid")),
        "P7-3": (
            month_end_score(days, "2016-06"),
            (r["FALN"] - r["HYG"]).rename("FALN_minus_HYG"),
        ),
    }


def main(argv=None) -> int:
    from knowledge.shared.eda.predictive import Look, run_look

    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args(argv)
    if not a.record:
        print("nothing run: pass --record for the one recorded run")
        return 0
    data = inputs()
    out = []
    for lid in ("P7-1", "P7-2", "P7-3"):
        score, ret = data[lid]
        look = Look(
            CARD, lid, FAMILY, TIER, HORIZON, QUESTIONS[lid], scope="time_series"
        )
        name = ret.name
        res = run_look(
            look, score.to_frame(name), ret.dropna().to_frame(name), plan_path=PLAN
        )
        out.append(
            {
                k: res.get(k)
                for k in (
                    "look_id",
                    "slope",
                    "t",
                    "n",
                    "ic_mean",
                    "p_value",
                    "bh_adjusted_p",
                )
            }
        )
        print(json.dumps(out[-1], default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
