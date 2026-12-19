"""IDEA-105: the reported rows of eda_plan.md §5 (a2)-(f), §2b and the panels, after the looks and the checks.

Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/run_rest.py
Writes results/rest.json, results/daily.csv.gz (scaled arms, label, seen CME window) and results/weights_weekly.csv.gz.
pysystemtrade 1993-01..2011-05 for everything counted or reported as unseen; CME 2010-2021 only in the 'seen' block.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks as C  # noqa: E402
import pst  # noqa: E402

cta = pst.cta
OUT = HERE / "results"
EPISODES = {"1997-07..1998-12 亚洲危机、油价 11 美元": ("1997-07", "1998-12"),
            "2000-09..2002-09 股市熊市": ("2000-09", "2002-09"),
            "2003-01..2007-12 商品牛市": ("2003-01", "2007-12"),
            "2008-07..2008-12 金融危机": ("2008-07", "2008-12"),
            "2010-01..2011-05 危机后反弹": ("2010-01", "2011-05")}  # fmt: skip


def r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def log(event: str, **kw) -> None:
    rec = {
        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "goal": "G163",
        "event": event,
        **kw,
    }
    with (HERE / "sandbox_log.jsonl").open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def quality(ctx) -> dict:
    lake = pst.lake()
    import duckdb

    q = (f"select instrument, session_date, max(ts) as last_ts from read_parquet('{lake}/table=multiple/**/*.parquet', "
         f"hive_partitioning=1) where session_date >= '{pst.START}' and session_date <= '{pst.END}' "
         f"group by 1, 2")  # fmt: skip
    t = duckdb.sql(q).df()
    t = t[t.instrument.isin(ctx.roots + list(pst.LABEL))]
    hour = pd.to_datetime(t["last_ts"]).dt.hour
    d = ctx.d
    z = (d.ret / d.ret.rolling(252, min_periods=60).std().shift(1)).abs()
    ok = ctx.ok.loc[ctx.first :]
    carry_live = d.carry.reindex(ok.index).ffill(limit=5).notna()
    trend_only = float((ok & ~carry_live).sum().sum() / ok.sum().sum())
    look_rows = json.loads((HERE / "p7_looks.json").read_text())
    return {
        "share_last_snapshot_not_23utc": r((hour != 23).mean(), 3),
        "carry_fill_by_root": {c: r(d.carry.reindex(d.ret.index)[c].notna()[d.ret[c].notna()].mean(), 3) for c in ctx.roots},
        "share_live_root_days_trend_only": r(trend_only, 3),
        "outliers_above_10sd": {c: int((z[c] > 10).sum()) for c in ctx.roots if (z[c] > 10).any()},
        "unit_factor_pst_over_cme": {c: r(pst.unit_factor(c), 3) for c in ctx.roots},
        "first_dates": {c: str(d.ret[c].first_valid_index().date()) for c in ctx.roots},
        "live_from": {c: str(ctx.ok[c].idxmax().date()) for c in ctx.roots},
        "look_sample": {x["look_id"]: x.get("n") for x in (look_rows if isinstance(look_rows, list) else [])},
        "scored_root_months": int(ctx.a.F.where(ctx.ok).reindex(ctx.me).notna().sum().sum()),
    }  # fmt: skip


def by_class(ctx) -> dict:
    """Monthly D split by class: each arm's scaled daily contributions summed by class, compounded approximately."""
    cls = pd.Series(pst.CLASS_OF)[ctx.roots]
    out, down = {}, ctx.lab_m < 0
    parts = {}
    for n in ("LO", "TC"):
        c = ctx.a.books[n].contrib.mul(ctx.k[n], axis=0).loc[ctx.first :]
        parts[n] = c.T.groupby(cls).sum().T
    for k in pst.CLASSES:
        dd = (parts["TC"][k] - parts["LO"][k]).groupby(lambda x: x.to_period("M")).sum()
        dd.index = dd.index.to_timestamp("M")
        dd = dd.reindex(ctx.D.index)
        out[k] = {"mean_D_down_pct": r(100 * dd[down].mean(), 3), "mean_D_up_pct": r(100 * dd[~down].mean(), 3),
                  "mean_D_all_pct": r(100 * dd.mean(), 3)}  # fmt: skip
    return out


def arms_vs_lo(ctx) -> dict:
    out = {}
    for n in ("trend", "carry", "TC"):
        dd = ctx.mon[n] - ctx.mon["LO"]
        out[n] = {"rule": C.rule(dd, ctx.lab_m), "stats": C.stats_m(ctx.mon[n])}
    return out


def panels(ctx) -> dict:
    import statsmodels.api as sm

    lab = ctx.lab.loc[ctx.first :]
    m = pd.DataFrame(
        {c: C.month(lab[c].dropna()) for c in ("SP500", "US10", "6040")}
    ).reindex(ctx.D.index)
    X = sm.add_constant(m[["SP500", "US10"]])
    fit = sm.OLS(ctx.D, X, missing="drop").fit(cov_type="HAC", cov_kwds={"maxlags": 3})
    corr = {
        n: {c: r(ctx.mon[n].corr(m[c]), 3) for c in ("6040", "SP500", "US10")}
        for n in ("LO", "TC")
    }
    corr["TC_vs_LO"] = r(ctx.mon["TC"].corr(ctx.mon["LO"]), 3)
    worst = ctx.lab_m <= ctx.lab_m.quantile(0.10)
    by_year = (ctx.D.groupby(ctx.D.index.year).sum() * 100).round(2)
    eps = {}
    for name, (a, b) in EPISODES.items():
        row = {}
        for n in ("LO", "TC"):
            x = ctx.mon[n].loc[a:b]
            row[n + "_pct"] = r(100 * ((1 + x).prod() - 1), 2)
        row["label_6040_pct"] = r(100 * ((1 + ctx.lab_m.loc[a:b]).prod() - 1), 2)
        eps[name] = row
    return {
        "P2_D_on_SP500_US10": {k: {"beta": r(fit.params[k], 3), "t": r(fit.tvalues[k], 2)} for k in ("const", "SP500", "US10")},
        "P8_corr": corr,
        "P3_worst_decile": {"months": int(worst.sum()), "threshold_pct": r(100 * ctx.lab_m.quantile(0.10), 2),
                            "mean_D_pct": r(100 * ctx.D[worst].mean(), 3), "mean_LO_pct": r(100 * ctx.mon["LO"][worst].mean(), 3),
                            "mean_TC_pct": r(100 * ctx.mon["TC"][worst].mean(), 3), "months_list": [str(x.date())[:7] for x in ctx.D[worst].index]},
        "D_by_year_pct": {int(k): float(v) for k, v in by_year.items()},
        "episodes": eps,
        "label_stats": {c: C.stats_m(m[c].dropna()) for c in ("SP500", "US10", "6040")},
    }  # fmt: skip


def base_book_proxy(ctx) -> dict:
    """SP500, US10 and the commodity arm, each scaled to 10%, equal weight, then the book scaled to 10% (§3)."""
    lab = ctx.lab.loc[ctx.start :]
    legs = {
        c: (C.scale_ex_ante(lab[c].fillna(0.0)) * lab[c].fillna(0.0))
        for c in ("SP500", "US10")
    }
    out, daily = {}, {}
    for n in ("LO", "TC"):
        b = (
            pd.concat([legs["SP500"], legs["US10"], ctx.scaled[n]], axis=1)
            .dropna()
            .mean(axis=1)
        )
        s = (C.scale_ex_ante(b) * b).dropna().loc[ctx.first :]
        daily[n] = s
        out[n] = C.stats_m(C.month(s).reindex(ctx.D.index).dropna())
    return out, daily


def seen_cme() -> tuple:
    """CME 2011-06..2021-12, G161's commodity roots and engine, LO beside TC; reported, never counted."""
    d = cta.load()
    sig = cta.ann_vol(d.ret)
    F = cta.combined(cta.trend_forecast(d, sig), cta.carry_forecast(d, sig))
    start = cta.book_start(d)
    ten = pd.DataFrame(10.0, index=sig.index, columns=sig.columns)
    sc, mon = {}, {}
    for n, f in (("LO", ten), ("TC", F)):
        b = cta.run_book(d, f, sig, classes=cta.COMMODITY, start=start)
        s = (C.scale_ex_ante(b.net.loc[start:]) * b.net.loc[start:]).dropna()
        sc[n] = s.loc["2011-06-01":]
        mon[n] = C.month(sc[n])
    D = mon["TC"] - mon["LO"]
    r1 = pd.read_csv(
        HERE.parent / "2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz",
        index_col=0,
        parse_dates=True,
    )["R1"]
    r1m = C.month(r1.loc[: cta.END]).reindex(D.index)
    es = d.ret["ES"].fillna(0.0) * 0.6 + d.ret["ZN"].fillna(0.0) * 0.4
    pm = C.month(es.loc["2011-06-01" : cta.END]).reindex(D.index)
    return {
        "window": f"{D.index[0].date()}..{D.index[-1].date()}",
        "rule_on_R1_down": C.rule(D, r1m), "rule_on_cme_6040_down": C.rule(D, pm),
        "LO": C.stats_m(mon["LO"]), "TC": C.stats_m(mon["TC"]),
        "note": "seen in G161 (TC = M-109's engine); the R1 label contains the base book's commodity module, so it partly favours TC by construction",
    }, sc  # fmt: skip


def main() -> None:
    ctx = C.build_context()
    log(
        "run_rest_start",
        trial=False,
        note="reported rows after the looks (ledger 74-76) and the checks",
    )
    full = C.rule(ctx.D, ctx.lab_m)
    k = ctx.D.index.year != 2008
    early = ctx.D.index.year <= 2005
    out = {
        "window": {"first_scaled": str(ctx.first.date()), "rule_months": f"{ctx.D.index[0].date()}..{ctx.D.index[-1].date()}"},
        "rule_full": full,
        "rule_without_2008": C.rule(ctx.D[k], ctx.lab_m[k]),
        "rule_1993_2005": C.rule(ctx.D[early], ctx.lab_m[early]),
        "quality": quality(ctx),
        "by_class": by_class(ctx),
        "arms_vs_lo": arms_vs_lo(ctx),
        "panels": panels(ctx),
    }  # fmt: skip
    bb, bb_daily = base_book_proxy(ctx)
    out["base_book_proxy"] = bb
    seen, seen_daily = seen_cme()
    out["seen_cme"] = seen
    OUT.mkdir(exist_ok=True)
    (OUT / "rest.json").write_text(
        json.dumps(out, indent=1, default=str, ensure_ascii=False) + "\n"
    )
    lab = ctx.lab.loc[ctx.first :]
    daily = pd.DataFrame({
        "LO": ctx.scaled["LO"], "TC": ctx.scaled["TC"], "trend": ctx.scaled["trend"], "carry": ctx.scaled["carry"],
        "P6040": (C.scale_ex_ante(lab["6040"].fillna(0.0)) * lab["6040"].fillna(0.0)),
        "BB_LO": bb_daily["LO"], "BB_TC": bb_daily["TC"],
    }).loc[ctx.first :]  # fmt: skip
    daily.round(7).to_csv(
        OUT / "daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    pd.DataFrame(seen_daily).round(7).to_csv(
        OUT / "seen_cme_daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    w = ctx.a.books["TC"].weights.mul(ctx.k["TC"], axis=0).loc[ctx.first :]
    w.resample("W-FRI").last().round(5).to_csv(
        OUT / "weights_weekly.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    log("run_rest_done", trial=False, rule_full_p=full["p"], rule_without_2008_p=out["rule_without_2008"]["p"],
        rule_1993_2005_p=out["rule_1993_2005"]["p"])  # fmt: skip
    print(
        json.dumps(
            {
                k: out[k]
                for k in ("window", "rule_full", "rule_without_2008", "rule_1993_2005")
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
