# 2026-12-19: created for G162 (IDEA-100 EDA). The three P7 looks of eda_plan.md §4 and the panels P1/P4/P8.
"""Train only, to 2021-12-31 (DX52/DX136). Each look runs once through ``run_look`` and is recorded in the signal ledger.

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/run_rest.py [--looks]

Without ``--looks`` only the panels are written (``results/panels.json``). ``--looks`` runs the three counted looks once.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea100_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"

QUESTIONS = {
    "P7-1": "BAA10Y z-score against its expanding mean and sd (>= 252 obs) at month-end vs module HC's next 21-session return (10% vol ex ante); ICE OAS not served before 2023-12, so BAA10Y alone (plan §0)",
    "P7-2": "BAA10Y change over the last 63 sessions at month-end vs module HC's next 21-session return",
    "P7-3": "sign of module HC's own excess return over the past 252 sessions at month-end vs its next 21-session return",
}


def log(event: str, **kw):
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G162",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def scores(ctx) -> dict:
    days = ctx.hc.daily.index
    baa = ctx.fred["BAA10Y"].dropna()
    baa_d = baa.reindex(days.union(baa.index)).ffill().reindex(days)
    me = C.month_ends(days)
    mu = baa.expanding(252).mean()
    sd = baa.expanding(252).std()
    z = ((baa - mu) / sd).reindex(days.union(baa.index)).ffill().reindex(me).dropna()
    ch = (baa_d - baa_d.shift(63)).reindex(me).dropna()
    cum = (1 + ctx.hc.daily).rolling(252).apply(np.prod, raw=True) - 1
    mom = np.sign(cum.reindex(me)).dropna()
    return {"P7-1": z, "P7-2": ch, "P7-3": mom}


def run_looks(ctx):
    from knowledge.shared.eda.predictive import Look, run_look

    sc = scores(ctx)
    ret = ctx.hc.daily.to_frame("HC")
    out = {}
    for lid in ("P7-1", "P7-2", "P7-3"):
        look = Look(
            card="IDEA-100",
            look_id=lid,
            family="credit",
            evidence_tier="novel",
            horizon=21,
            question=QUESTIONS[lid],
            scope="time_series",
        )
        r = run_look(look, sc[lid].to_frame("HC"), ret, plan_path=HERE / "eda_plan.md")
        out[lid] = {
            k: r.get(k)
            for k in (
                "ic_mean",
                "slope",
                "t",
                "n",
                "p_value",
                "bh_adjusted_p",
                "n_family_specs",
                "ledger_id",
            )
        }
        log(
            "p7_look",
            look=lid,
            trial=False,
            counted_look=True,
            **{
                k: (
                    None
                    if v is None
                    else (
                        float(v)
                        if isinstance(v, (int, float, np.floating, np.integer))
                        else v
                    )
                )
                for k, v in out[lid].items()
            },
        )
    # run_look itself appends each record to p7_looks.json (the repo format); this is only the summary
    (OUT / "p7_results.json").write_text(json.dumps(out, indent=2, default=float))
    return out


def panels(ctx) -> dict:
    r = ctx.ret
    p1 = {
        "etf": {
            c: {
                "first": str(r[c].first_valid_index().date()),
                "last": str(r[c].last_valid_index().date()),
                "missing_after_first": int(
                    r[c].loc[r[c].first_valid_index() :].isna().sum()
                ),
            }
            for c in r.columns
        },
        "BAA10Y": {
            "first": str(ctx.fred["BAA10Y"].first_valid_index().date()),
            "last": str(ctx.fred["BAA10Y"].last_valid_index().date()),
        },
        "ICE_OAS": "not in the lake; FRED serves BAMLC0A0CM and BAMLH0A0HYM2 only from 2023-12-18 (checked 2026-12-19)",
        "ZN": None
        if getattr(ctx.zn, "error", None)
        else {"hedged_first": str(ctx.zn.daily.index[0].date())},
        "hc_first": str(ctx.hc.daily.index[0].date()),
        "months_lqd_only": int((ctx.hc.legs["HYG"] == 0).sum()),
        "months": int(len(ctx.hc.legs)),
        "hedge_ratio_range": {
            f: [round(float(ctx.hc.h[f].min()), 3), round(float(ctx.hc.h[f].max()), 3)]
            for f in C.FUNDS
        },
        "hc_realised_vol": round(float(ctx.hc.daily.std() * np.sqrt(252)), 4),
        "hc_realised_vol_ex_2008": round(
            float(
                ctx.hc.daily.drop(ctx.hc.daily.loc["2008-09":"2009-06"].index).std()
                * np.sqrt(252)
            ),
            4,
        ),
    }
    log_a = [
        json.loads(x) for x in LOG.read_text().splitlines() if "arm A reproduction" in x
    ]
    p1["arm_A_reproduction"] = log_a[-1] if log_a else None
    by_year = (1 + ctx.hc.daily).groupby(ctx.hc.daily.index.year).prod() - 1
    p4 = {
        "hc_by_year": {int(k): round(float(v), 4) for k, v in by_year.items()},
        "hc_windows": {
            k: round(float((1 + ctx.hc.daily.loc[a:b]).prod() - 1), 4)
            for k, (a, b) in C.WINDOWS.items()
        },
    }
    hcm = C.monthly(ctx.hc.daily)
    p4["hc_share_positive_years"] = f"{int((by_year > 0).sum())} of {len(by_year)}"
    p4["hc_mean_by_half"] = {
        "2003-2012": round(float(ctx.hc.daily.loc[:"2012"].mean() * 252), 4),
        "2013-2021": round(float(ctx.hc.daily.loc["2013":].mean() * 252), 4),
    }
    p4["hc_monthly_skew"] = round(float(hcm.skew()), 3)
    out = {"P1": p1, "P4": p4}
    OUT.mkdir(exist_ok=True)
    (OUT / "panels.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    # page series
    ser = pd.DataFrame(
        {
            "HC": ctx.hc.daily,
            "LQD_hedged": ctx.hc.u["LQD"],
            "HYG_hedged": ctx.hc.u["HYG"],
        }
    )
    ser.round(10).to_csv(OUT / "hc_daily.csv.gz")
    hold = ctx.hc.hold.copy()
    hold.columns = [f"w_{c}" for c in hold.columns]
    pd.concat([ctx.hc.h.add_prefix("h_"), hold], axis=1).round(6).to_csv(
        OUT / "hc_monthly.csv"
    )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--looks", action="store_true")
    a = ap.parse_args()
    ctx = C.build_context()
    print(json.dumps(panels(ctx), indent=1, ensure_ascii=False)[:2500])
    if a.looks:
        print(json.dumps(run_looks(ctx), indent=1, default=float))
