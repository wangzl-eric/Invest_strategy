# 2026-12-19: G162, post hoc (not in the plan): HC's parameter neighbourhood, train only, descriptive, no trial.
"""Module HC at hedge windows 126/252/504 and vol windows 21/63/126 sessions, 2003-2021 (to 2021-12-31 only).

The plan's form is 252/63. Written after the plan's run; it changes no verdict and no setting. Logged in sandbox_log.jsonl.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea100_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def main():
    ctx = C.build_context()
    rows = []
    for win in (126, 252, 504):
        for vw in (21, 63, 126):
            hc = C.build_hc(ctx.ret, ctx.rf, win=win, volwin=vw)
            d = hc.daily.loc["2004-08-01":]  # common start for every window
            mean, vol = float(d.mean() * 252), float(d.std() * np.sqrt(252))
            m = C.monthly(d)
            rows.append(
                {
                    "hedge_window": win,
                    "vol_window": vw,
                    "ann_mean": round(mean, 4),
                    "ann_vol": round(vol, 4),
                    "sharpe": round(mean / vol, 3),
                    "nw_t": round(C._nw_t(m), 2),
                    "covid": round(
                        float((1 + d.loc["2020-02-19":"2020-03-23"]).prod() - 1), 4
                    ),
                }
            )  # noqa: E501
    # the unscaled pair: equal notional of each hedged leg, no vol scaling (h from 252 sessions)
    u = ctx.hc.u.loc["2008-05-01":]
    p = u.mean(axis=1)
    rows.append(
        {
            "hedge_window": 252,
            "vol_window": "none (equal notional, from 2008-05)",
            "ann_mean": round(float(p.mean() * 252), 4),
            "ann_vol": round(float(p.std() * np.sqrt(252)), 4),
            "sharpe": round(float(p.mean() / p.std() * np.sqrt(252)), 3),
            "nw_t": round(C._nw_t(C.monthly(p)), 2),
            "covid": round(float((1 + p.loc["2020-02-19":"2020-03-23"]).prod() - 1), 4),
        }
    )  # noqa: E501
    (HERE / "results" / "neighbourhood.json").write_text(json.dumps(rows, indent=1))
    with (HERE / "sandbox_log.jsonl").open("a") as f:
        f.write(
            json.dumps(
                {
                    "time": dt.datetime.now()
                    .astimezone()
                    .isoformat(timespec="seconds"),
                    "goal": "G162",
                    "event": "post hoc neighbourhood of HC (not in plan; descriptive, no trial)",
                    "trial": False,
                    "data_to": "2021-12-31",
                    "rows": rows,
                }
            )
            + "\n"
        )  # noqa: E501
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
