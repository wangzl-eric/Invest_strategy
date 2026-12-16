"""IDEA-097 EDA (G148): the three P7 looks of eda_plan.md §4, the panels P1/P4/P8/P2/P3, and the page's series.

Train only, to 2021-12-31 (DX52/DX136). Each look runs once through ``run_look`` and is recorded in the signal ledger.
Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_eda_curve-steepener/run_rest.py [--looks]``.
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
spec = importlib.util.spec_from_file_location("idea097_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
OUT = HERE / "results"
LOG = HERE / "sandbox_log.jsonl"


def log(event: str, **kw):
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G148",
        "event": event,
        **kw,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def scores(ctx) -> dict:
    s1 = C.signal(ctx)
    f = ctx.fred
    me = C.month_ends(f.index)
    dch = (f["DFF"] - f["DFF"].shift(126)).loc[me]
    s2 = (dch < -0.75).astype(float)[dch.notna()]
    cme = ctx.carry.reindex(me).dropna()
    s3 = np.sign(cme)
    return {"P7-1": s1, "P7-2": s2, "P7-3": s3}


QUESTIONS = {
    "P7-1": "sign of the 2s10s slope's 6-month change at month-end vs the DV01-neutral steepener's next 21-session return (FRED, 10% vol ex ante)",
    "P7-2": "easing state (126-session DFF change below -0.75) at month-end vs the steepener's next 21-session return",
    "P7-3": "sign of the steepener's carry per DV01 at month-end vs its next 21-session return",
}


def run_looks(ctx):
    from knowledge.shared.eda.predictive import Look, run_look

    sc = scores(ctx)
    ret = ctx.st.to_frame("STEEP")
    out = {}
    for lid in ("P7-1", "P7-2", "P7-3"):
        look = Look(
            card="IDEA-097",
            look_id=lid,
            family="rates_curve",
            evidence_tier="novel",
            horizon=21,
            question=QUESTIONS[lid],
            scope="time_series",
        )
        r = run_look(
            look, sc[lid].to_frame("STEEP"), ret, plan_path=HERE / "eda_plan.md"
        )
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
        log("p7_look", look=lid, trial=False, counted_look=True, **out[lid])
    return out


def panels(ctx) -> dict:
    f, st = ctx.fred, ctx.st
    s1 = C.signal(ctx)
    runs = (s1 != s1.shift()).cumsum()
    p1 = {
        "first_dates": {c: str(f[c].first_valid_index().date()) for c in f.columns},
        "missing_share_after_start": {
            c: round(float(f[c].loc[f["DGS2"].first_valid_index() :].isna().mean()), 4)
            for c in f.columns
        },
        "pit_lag_days_DGS": 1,
        "signal_months": int(len(s1)),
        "signal_share_steepener": round(float((s1 > 0).mean()), 3),
        "signal_changes": int((s1 != s1.shift()).sum() - 1),
        "longest_run_months": int(runs.value_counts().max()),
    }
    dec = st.groupby((st.index.year // 10) * 10).apply(
        lambda r: float((1 + r).prod() - 1)
    )
    m = (1 + st).resample("ME").prod() - 1
    p4 = {
        "steepener_return_by_decade": {str(k): round(v, 3) for k, v in dec.items()},
        "steepener_sharpe_unsigned": round(
            float(st.mean() / st.std() * np.sqrt(252)), 3
        ),
    }
    # P8: redundancy
    y = ctx.y
    carry049 = (
        (y["DGS10"] - y["DTB3"])
        / pd.Series(C.par_duration(10, y["DGS10"]), index=y.index)
    ).reindex(s1.index)
    ief = ctx.etf["ret"]["IEF"].dropna()
    ief_m = (1 + ief).resample("ME").prod() - 1
    tr = np.sign((1 + ief_m).rolling(12).apply(np.prod, raw=True) - 1)
    g = pd.read_csv(
        HERE.parent / "2026-12-16_module-profiles" / "results" / "streams.csv.gz",
        index_col=0,
        parse_dates=True,
    ).loc[: C.TRAIN_END]
    j = pd.concat([st.rename("st"), g["TERM"], g["SPY"]], axis=1).dropna()
    p8 = {
        "corr_signal_vs_idea049_carry_proxy": round(float(s1.corr(carry049)), 3),
        "corr_signal_vs_ief_12m_trend_sign": round(
            float(
                pd.concat([s1, tr.reindex(s1.index, method="ffill")], axis=1)
                .dropna()
                .corr()
                .iloc[0, 1]
            ),
            3,
        ),
        "corr_steepener_vs_TERM_daily": round(float(j["st"].corr(j["TERM"])), 3),
        "corr_steepener_vs_SPY_daily": round(float(j["st"].corr(j["SPY"])), 3),
        "overlap": f"{j.index[0].date()} to {j.index[-1].date()}",
    }
    spy = ctx.etf["ret"]["SPY"].dropna()
    spy_m = (1 + spy).resample("ME").prod() - 1
    jm = pd.concat([m.rename("st"), spy_m.rename("spy")], axis=1).dropna()
    worst = jm["spy"] <= jm["spy"].quantile(0.10)
    p3 = {
        "steepener_mean_month_in_worst10pct_spy": round(
            float(jm.loc[worst, "st"].mean()), 4
        ),
        "steepener_mean_month_other": round(float(jm.loc[~worst, "st"].mean()), 4),
        "months_worst": int(worst.sum()),
    }
    return {
        "P1": p1,
        "P4": p4,
        "P8": p8,
        "P3": p3,
        "P6": "not run (see eda.md section 3)",
    }


def scope_comparison(ctx) -> dict:
    """Failure review step 4: the same seven turns and the same persistence statistic on other slopes. Descriptive."""
    f = ctx.fred
    out = {}
    for name, a, b in (
        ("2s10s", "DGS2", "DGS10"),
        ("2s5s", "DGS2", "DGS5"),
        ("3m10y", "DTB3", "DGS10"),
    ):
        s = (f[b] - f[a]).dropna()
        ms = s.loc[C.month_ends(s.index)]
        vr6, z6, _ = C._vr(ms.diff(), 6)
        vr3, z3, _ = C._vr(ms.diff(), 3)
        ch = [
            C._at_month(s, C._shift_months(ym, 12)) - C._at_month(s, ym)
            for ym in C.FIRST_CUTS
        ]
        out[name] = {
            "VR3": round(vr3, 3),
            "VR6": round(vr6, 3),
            "z6": round(z6, 2),
            "steepened_after_first_cut": int(sum(c > 0 for c in ch)),
            "mean_change_12m_after_cut": round(float(np.mean(ch)), 2),
        }
    # persistence inside and outside easing: VR on months in the easing state only (descriptive)
    s = (f["DGS10"] - f["DGS2"]).dropna()
    ms = s.loc[C.month_ends(s.index)]
    dch = (f["DFF"] - f["DFF"].shift(126)).loc[ms.index]
    d1 = ms.diff()
    ac = {}
    for lab, mask in (
        ("easing", dch < -0.75),
        ("hiking", dch > 0.75),
        ("other", (dch >= -0.75) & (dch <= 0.75)),
    ):
        x = d1[mask.shift(1, fill_value=False)]
        prev = d1.shift(1)[mask.shift(1, fill_value=False)]
        ac[lab] = {
            "months": int(mask.sum()),
            "autocorr_1m": round(float(x.corr(prev)), 3),
            "mean_change_bp": round(float(x.mean() * 100), 1),
        }
    out["slope_change_by_state"] = ac
    return out


def main():
    ctx = C.build_context()
    OUT.mkdir(exist_ok=True)
    res = {}
    if "--looks" in sys.argv:
        res["looks"] = run_looks(ctx)
    res["panels"] = panels(ctx)
    res["scope_comparison"] = scope_comparison(ctx)
    # page series (descriptive; the signed path is shown as the look's object, read after the look was recorded)
    s1 = C.signal(ctx)
    daily_pos = s1.reindex(ctx.st.index).shift(1).ffill()
    signed = (daily_pos * ctx.st).dropna()
    fut = C.futures_steepener(ctx)
    k_f = C.scale_ex_ante(fut)
    fut_s = (k_f * fut).dropna()
    daily = pd.DataFrame(
        {
            "steep": ctx.st,
            "steep_signed": signed,
            "slope": ctx.slope,
            "dff": ctx.fred["DFF"],
            "fut_steep": fut_s,
        }
    ).loc[: C.TRAIN_END]
    daily.to_csv(OUT / "daily.csv.gz", float_format="%.6g")
    (OUT / "rest.json").write_text(json.dumps(res, indent=1, default=str))
    w = pd.DataFrame(
        {
            "D2": ctx.D["D2"],
            "D10": ctx.D["D10"],
            "DGS2": ctx.fred["DGS2"],
            "DGS10": ctx.fred["DGS10"],
        }
    )
    w.loc[C.month_ends(w.index)].to_csv(
        OUT / "dv01_weights_monthly.csv.gz", float_format="%.5g"
    )
    log(
        "panels_and_page_series",
        trial=False,
        counted_look=False,
        note="descriptive panels, scope comparison, page series",
    )
    print(json.dumps(res, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
