"""IDEA-106 EDA (G208): standard panels P1, P4, P8 (eda_plan.md §4). Description only: no return is read.

P1 input audit (coverage, publication days, revisions, adjusted against unadjusted surveys, S/H/G through time);
P4 the state against the event list and the regime proxies (same month end; ``bear_rebound`` to 2021-12-31 only, with
the state in force that month), and the state's share by period; P8 overlap with conditioners already held or tested.
Writes results/panels.json. Run after ``eda run`` (reads results/state_monthly.csv.gz):

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_soft-hard-momentum/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


ST = _load("idea106_state", HERE / "state.py")
PERIODS = {"2001-06–2007": ("2001-06", "2007-12"), "2008–2013": ("2008-01", "2013-12"),
           "2014–2019": ("2014-01", "2019-12"), "2020–2021": ("2020-01", "2021-12"),
           "2022–2025-09": ("2022-01", "2025-09")}  # fmt: skip


def _f(x, k=3):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if not np.isfinite(x) else round(x, k)


def overlap(a: pd.Series, b: pd.Series) -> dict:
    d = pd.concat([a, b], axis=1).dropna()
    x, y = d.iloc[:, 0], d.iloc[:, 1]
    return {"months": len(d), "both_on": _f(((x == 1) & (y == 1)).mean()), "corr": _f(x.corr(y)),
            "state_on_given_other_on": _f(x[y == 1].mean()), "other_on_given_state_on": _f(y[x == 1].mean()),
            "other_share_on": _f(y.mean())}  # fmt: skip


def p1(rows, series, cells) -> dict:
    rep = json.loads(
        (
            REPO / "data/verification/fred/macro/alfred_us/2026-12-21/report.json"
        ).read_text()
    )
    per = rep["per_series"]
    cov = {}
    for sid in ST.RULE + [ST.DALLAS] + ST.SA_SURVEYS:
        p = per[sid]
        z = series.get(f"{sid}|z12")
        cov[sid] = {
            "side": p.get("side"), "what": p.get("what"), "first": p.get("first"),
            "first_vintage": p.get("first_vintage"), "real_time_from": p.get("real_time_from"),
            "release_day_median": (p.get("L5_release_days_after_month_start") or {}).get("median"),
            "revision_share": (p.get("L7_revisions") or {}).get("revision_share_of_spread"),
            "first_month_end_with_z": (str(z.first_valid_index().date()) if z is not None and z.notna().any() else None),
            "months_with_z": int(z.notna().sum()) if z is not None else 0,
        }  # fmt: skip
    rev = {}
    for sid in ST.HARD:
        a, b = series[f"{sid}|z12"], series[f"{sid}|zrev12"]
        d = pd.concat([a, b], axis=1).dropna()
        rev[sid] = {"corr_first_vs_revised_z": _f(d.iloc[:, 0].corr(d.iloc[:, 1])),
                    "mean_abs_diff_z": _f((d.iloc[:, 0] - d.iloc[:, 1]).abs().mean()),
                    "sign_differs": _f((np.sign(d.iloc[:, 0]) != np.sign(d.iloc[:, 1])).mean())}  # fmt: skip
    H, Hr = cells["H|w12_t0_mich"], cells["Hrev|w12"]
    d = pd.concat([H, Hr], axis=1).dropna()
    rev["H_side"] = {
        "corr": _f(d.iloc[:, 0].corr(d.iloc[:, 1])),
        "mean_abs_diff": _f((d.iloc[:, 0] - d.iloc[:, 1]).abs().mean()),
    }
    sa_nsa = {}
    pairs = {"GACDFSA066MSFRBPHI": "GACDFNA066MNFRBPHI", "NOCDFSA066MSFRBPHI": "NOCDFNA066MNFRBPHI",
             "GACDISA066MSFRBNY": "GACDINA066MNFRBNY", "NOCDISA066MSFRBNY": "NOCDINA066MNFRBNY",
             "BACTSAMFRBDAL": "BACTUAMFRBDAL"}  # fmt: skip
    for sa, nsa in pairs.items():
        a = ST.as_of(rows[sa], ST.READ_TO)
        b = ST.as_of(rows[nsa], ST.READ_TO)
        ca, cb = a - a.shift(12), b - b.shift(12)
        d = pd.concat([ca, cb], axis=1).dropna()
        sa_nsa[sa] = {"nsa": nsa, "corr_12m_change": _f(d.iloc[:, 0].corr(d.iloc[:, 1])),
                      "revision_share_sa": per[sa]["L7_revisions"]["revision_share_of_spread"],
                      "revision_share_nsa": per[nsa]["L7_revisions"]["revision_share_of_spread"]}  # fmt: skip
    return {"coverage": cov, "first_vs_revised_hard": rev, "sa_vs_nsa": sa_nsa,
            "source": "verification report data/verification/fred/macro/alfred_us/2026-12-21/report.json and "
                      "results/series_monthly.csv.gz"}  # fmt: skip


def p4(cells, reg_me) -> dict:
    from knowledge.shared.eda.events import load_events

    state = cells[f"state|{ST.BASE_CELL}"]
    ev = load_events()
    ev = ev[pd.to_datetime(ev["date"]) <= ST.READ_TO]
    rows = []
    for _, e in ev.iterrows():
        d = pd.Timestamp(e["date"])
        before = state[state.index < d]
        rows.append({"event": e["name"], "date": str(d.date()), "group": e["group"],
                     "state_in_force": (None if before.empty else int(before.iloc[-1])),
                     "decided_at": (None if before.empty else str(before.index[-1].date()))})  # fmt: skip
    reg = {}
    for name in ("equity_drawdown", "high_inflation", "qe_expanding", "curve_inverted"):
        reg[name] = overlap(state, reg_me[name])
        reg[name]["pairing"] = "state and proxy at the same month end, to 2025-09"
    rb = reg_me["bear_rebound"]
    d = pd.concat([state.shift(1), rb], axis=1)
    d = d[d.index <= ST.TRAIN_END]
    reg["bear_rebound"] = overlap(d.iloc[:, 0], d.iloc[:, 1])
    reg["bear_rebound"][
        "pairing"
    ] = "state in force (decided the month end before) against the rebound month, to 2021-12"
    periods = {}
    for label, (a, b) in PERIODS.items():
        w = cells[
            (cells.index >= a) & (cells.index <= pd.Period(b).to_timestamp(how="end"))
        ]
        periods[label] = {
            ST.cell_name(*c): _f(w[f"state|{ST.cell_name(*c)}"].mean())
            for c in ST.CELLS
        }
        periods[label]["months"] = len(w)
        periods[label]["dallas"] = _f(w["state|dallas"].mean())
    return {"events": rows, "regimes": reg, "share_by_period": periods}


def p8(cells, ends) -> dict:
    from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes

    state = cells[f"state|{ST.BASE_CELL}"]
    close = load_etf_panel(["SPY"], start="2000-01-01")["close"]["SPY"]
    idx = close.dropna().index
    me_days = pd.DatetimeIndex(
        pd.Series(idx, index=idx).groupby(idx.to_period("M")).max().to_numpy()
    )
    me = close.reindex(me_days)
    trend_off = (me < me.rolling(10, min_periods=10).mean()).astype(float).reindex(ends)
    f = load_fred(["VIXCLS", "VXVCLS"], start="2007-01-01")
    ratio = (f["VIXCLS"] / f["VXVCLS"]).dropna()
    alarm = (ratio >= 1.0).groupby(ratio.index.to_period("M")).max().astype(float)
    inv = pd.Series(alarm.reindex(ends.to_period("M")).to_numpy(), index=ends)
    curve = load_regimes(["curve_inverted"], start="2000-01-01")[
        "curve_inverted"
    ].reindex(ends, method="ffill")
    out = {
        "trend_10m_off_spy": overlap(state, trend_off),
        "vix_over_vix3m_at_or_above_1_in_month": overlap(state, inv),
        "curve_inverted": overlap(state, curve),
        "gap_with_dallas_added": overlap(state, cells["state|dallas"]),
    }
    agree = {}
    for c in ST.CELLS:
        n = ST.cell_name(*c)
        d = cells[[f"state|{ST.BASE_CELL}", f"state|{n}"]].dropna()
        agree[n] = _f((d.iloc[:, 0] == d.iloc[:, 1]).mean())
    out["grid_agreement_with_base"] = agree
    out["notes"] = {
        "trend_10m_off_spy": "SPY month-end close below the mean of its last 10 month-end closes (IDEA-086/037's rule)",
        "vix": "any session in the month with VIX/VIX3M >= 1 (FRED VIXCLS / VXVCLS, from 2007-12): IDEA-094's alarm "
               "level, without its 21-session spacing and confirmation steps",
    }  # fmt: skip
    return out


def main() -> int:
    ck = _load("idea106_checks", HERE / "checks.py")
    ctx = ck.build_context()
    out = {
        "P1": p1(ctx.rows, ctx.series, ctx.cells),
        "P4": p4(ctx.cells, ctx.reg_me),
        "P8": p8(ctx.cells, ctx.ends),
    }
    (ST.OUT / "panels.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False, default=str) + "\n"
    )
    print(json.dumps(out["P8"], indent=1)[:3000])
    print(json.dumps(out["P4"]["regimes"], indent=1))
    print(json.dumps(out["P4"]["share_by_period"], indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
