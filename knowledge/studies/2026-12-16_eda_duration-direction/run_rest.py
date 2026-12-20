"""IDEA-101 EDA (G156): the three P7 looks of eda_plan.md §4, the per-period table (§4a), the panels and §4b.

Train only, to 2021-12-31 (DX52/DX136). Each look runs once through ``run_look`` and is recorded in the signal ledger.
Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_eda_duration-direction/run_rest.py [--looks]``.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea101_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"
TD = 252
QUESTIONS = {
    "P7-1": "trend score (1/2 sign of IEF's 12-month + 1/2 sign of its 1-month excess return) at month-end vs the 10%-vol IEF excess return over the next 21 sessions",
    "P7-2": "policy-path score (2-year minus fed funds: > 0.50 short, < -0.25 long) at month-end vs the 10%-vol IEF excess return over the next 21 sessions",
    "P7-3": "inflation score (CPI yoy > 4% and rising: short) at month-end vs the 10%-vol IEF excess return over the next 21 sessions",
}
COL = {"P7-1": "tr", "P7-2": "pp", "P7-3": "inf"}


def log(event: str, **kw):
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G156",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def run_looks(ctx):
    from knowledge.shared.eda.predictive import Look, run_look

    sc = ctx.sc.loc["2008-01-01":"2021-11-30"]
    ret = ctx.st.loc["2008-01-01":].to_frame("IEF")
    out = {}
    for lid, col in COL.items():
        look = Look(
            card="IDEA-101",
            look_id=lid,
            family="ts_momentum",
            evidence_tier="novel",
            horizon=21,
            question=QUESTIONS[lid],
            scope="time_series",
        )
        r = run_look(look, sc[col].to_frame("IEF"), ret, plan_path=HERE / "eda_plan.md")
        keys = (
            "ic_mean",
            "slope",
            "t",
            "n",
            "p_value",
            "bh_adjusted_p",
            "n_family_specs",
            "ledger_id",
        )
        out[lid] = {k: r.get(k) for k in keys}
        log("p7_look", look=lid, trial=False, counted_look=True, **out[lid])
    return out


def ann(r: pd.Series) -> float:
    return (
        float((1 + r).prod() ** (TD / max(len(r), 1)) - 1) if len(r) else float("nan")
    )


def comp(r: pd.Series) -> float:
    return float((1 + r).prod() - 1)


def per_period(ctx) -> dict:
    """§4a: each score's stream and D's stream by rising period, against always long, with the share short."""
    st = ctx.st
    out = {}
    for c in ("tr", "pp", "inf", "D"):
        s = C.stream(ctx, ctx.sc[c])
        pos = ctx.sc[c].reindex(st.index).shift(1).ffill()
        rows, mask = {}, pd.Series(False, index=st.index)
        for p, (a, b) in C.PERIODS.items():
            rs, rl = comp(s.loc[a:b]), comp(st.loc[a:b])
            rows[p] = {
                "score": rs,
                "always_long": rl,
                "diff": rs - rl,
                "share_short": float((pos.loc[a:b] < 0).mean()),
            }
            mask.loc[a:b] = True
        w = st.loc[C.WINDOW[0] : C.WINDOW[1]].index
        rest = w[~mask.reindex(w).to_numpy()]
        rows["outside (annual)"] = {
            "score": ann(s.reindex(rest).dropna()),
            "always_long": ann(st.reindex(rest)),
            "diff": ann(s.reindex(rest).dropna()) - ann(st.reindex(rest)),
            "share_short": float((pos.reindex(rest) < 0).mean()),
        }
        d = [rows[p]["diff"] for p in C.PERIODS]
        rows["guard"] = {
            "beats_in": int(sum(x > 0 for x in d)),
            "sum_without_best": float(sum(d) - max(d)),
        }
        whole = s.loc[C.WINDOW[0] : C.WINDOW[1]]
        rows["whole"] = {
            "sharpe": float(whole.mean() / whole.std() * np.sqrt(TD)),
            "annual": ann(whole),
        }
        out[c] = rows
    lw = st.loc[C.WINDOW[0] : C.WINDOW[1]]
    out["always_long"] = {
        "sharpe": float(lw.mean() / lw.std() * np.sqrt(TD)),
        "annual": ann(lw),
    }
    return out


def p1(ctx) -> dict:
    sc = ctx.sc.loc[C.WINDOW[0] : C.WINDOW[1]]
    out = {}
    for c in ("tr", "pp", "inf", "D"):
        x = np.sign(sc[c])
        runs = (x != x.shift()).cumsum()
        out[c] = {
            "long": float((x > 0).mean()),
            "flat": float((x == 0).mean()),
            "short": float((x < 0).mean()),
            "changes_a_year": float((x != x.shift()).iloc[1:].sum() / (len(x) / 12)),
            "longest_run_months": int(runs.value_counts().max()),
        }
    out["months"] = int(len(sc))
    return out


def p8_p3(ctx) -> dict:
    sc = ctx.sc.loc[C.WINDOW[0] : C.WINDOW[1]]
    corr_scores = sc[["tr", "pp", "inf", "D"]].corr().round(3).to_dict()
    st = ctx.st
    streams = pd.DataFrame(
        {c: C.stream(ctx, ctx.sc[c]) for c in ("tr", "pp", "inf", "D")}
    ).loc[C.WINDOW[0] : C.WINDOW[1]]
    streams["always_long"] = st
    m = (1 + streams).groupby(streams.index.to_period("M")).prod() - 1
    spy = ctx.x["SPY"]
    spym = ((1 + spy).groupby(spy.index.to_period("M")).prod() - 1).reindex(m.index)
    corr_streams = m.corr().round(3).to_dict()
    corr_spy = m.corrwith(spym).round(3).to_dict()
    worst = spym <= spym.quantile(0.10)
    tails = {
        c: {
            "worst10pct_equity_months": float(m[c][worst].mean()),
            "others": float(m[c][~worst].mean()),
        }
        for c in m
    }
    return {
        "score_corr": corr_scores,
        "stream_corr_monthly": corr_streams,
        "stream_corr_spy": corr_spy,
        "p3_tails": tails,
        "worst_months": int(worst.sum()),
    }


def pre2008(ctx) -> dict:
    """§4b: the same scores on a FRED-built 10-year bond before 2008 (descriptive only)."""
    from knowledge.shared.eda.data import load_fred

    days = (
        load_fred(["DGS10"], start="1962-01-01", clock=C.TRAIN_END)["DGS10"]
        .dropna()
        .index
    )
    f = load_fred(
        ["DGS10", "DGS2", "DTB3", "DFF", "CPIAUCSL"],
        on=days,
        start="1962-01-01",
        clock=C.TRAIN_END,
    )
    f = f.loc[:"2007-12-31"]
    y = f / 100
    bill = y["DTB3"].fillna(y["DFF"])
    D10 = (1 / y["DGS10"]) * (1 - (1 + y["DGS10"] / 2) ** (-20))
    r = (
        (y["DGS10"].shift(1) - bill.shift(1)) / TD - D10.shift(1) * y["DGS10"].diff()
    ).dropna()
    k = C.scale_ex_ante(r)
    stb = (k * r).dropna()
    me = C.month_ends(r.index)
    mret = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    mret.index = me[: len(mret)]
    ctx2 = type("X", (), {})()
    ctx2.me, ctx2.mret, ctx2.fred = me, mret, f
    sc = C.scores(ctx2)
    periods = {"1977-01..1981-09": ("1977-01", "1981-09"), "1993-10..1994-11": ("1993-10", "1994-11"), "1998-10..2000-01": ("1998-10", "2000-01"), "2004-06..2006-06": ("2004-06", "2006-06")}  # fmt: skip
    out = {"from": str(stb.index[0].date())}
    mask = pd.Series(False, index=stb.index)
    for c in ("tr", "pp", "inf", "D"):
        pos = sc[c].reindex(stb.index).shift(1).ffill()
        s = (pos * stb).dropna()
        row = {}
        for p, (a, b) in periods.items():
            row[p] = {"score": comp(s.loc[a:b]), "always_long": comp(stb.loc[a:b])}
            mask.loc[a:b] = True
        row["sharpe_all"] = float(s.mean() / s.std() * np.sqrt(TD))
        out[c] = row
    out["always_long_sharpe"] = float(stb.mean() / stb.std() * np.sqrt(TD))
    return out


def main():
    ctx = C.build_context()
    OUT.mkdir(exist_ok=True)
    path = OUT / "rest.json"
    res = json.loads(path.read_text()) if path.exists() else {}
    if "--looks" in sys.argv:
        res["looks"] = run_looks(ctx)
        path.write_text(
            json.dumps(res, indent=1, default=float) + "\n"
        )  # the looks are saved before anything else runs
        print(json.dumps(res["looks"], indent=1, default=float))
        return
    res["per_period"] = per_period(ctx)
    res["p1"] = p1(ctx)
    res["p8_p3"] = p8_p3(ctx)
    res["pre2008"] = pre2008(ctx)
    log(
        "panels",
        trial=False,
        counted_look=False,
        note="per-period table, P1, P8, P3, pre-2008 description",
    )
    sc = ctx.sc.loc[C.WINDOW[0] :].copy()
    sc.to_csv(OUT / "scores_monthly.csv", float_format="%.6g", date_format="%Y-%m-%d")
    daily = pd.DataFrame(
        {
            "st": ctx.st,
            **{f"s_{c}": C.stream(ctx, ctx.sc[c]) for c in ("tr", "pp", "inf", "D")},
        }
    ).loc["2008-01-01" : C.TRAIN_END]
    daily.to_csv(OUT / "daily.csv.gz", float_format="%.6g", date_format="%Y-%m-%d")
    path.write_text(json.dumps(res, indent=1, default=float) + "\n")
    print(
        json.dumps({k: res[k] for k in ("looks",) if k in res}, indent=1, default=float)
    )
    for c, rows in res["per_period"].items():
        print(c, json.dumps(rows, default=lambda x: round(x, 4))[:600])


if __name__ == "__main__":
    main()
