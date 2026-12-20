# 2026-12-16: created by researcher session spare-4 (lead goal G141). Diagnosis of the reconstruction test (plan section 5:
# "if a book fails, say which link is missing"). Post hoc: written after the test's result; changes no signal and no verdict.
"""Where the structural rebuild loses the book, link by link. Training years only.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/diagnose.py      # after signals.py

Ladder per book (each row adds one link): L0 the book's own targets through the engine (plumbing check); L1 each premium's
trend-cut unit return times the book's month-end notional of that sleeve (time-varying); L2 the same with the average
notional (the plan's constants); L3 = L2 + VOLT (the plan's rebuild before the tiers); L4 the plan's rebuild. Also TREND split
into its static part (holding the average score) and its timing part. Writes ``results/diagnosis.json``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g141_signals", HERE / "signals.py")
sg = importlib.util.module_from_spec(spec)
sys.modules["g141_signals"] = sg
spec.loader.exec_module(sg)
TD = sg.TD


def daily_path(s, monthly: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Month-end notionals as held: from the session after the decision close (filled at that open)."""
    return monthly.reindex(s.ctx.universe.index).ffill().shift(1).reindex(index)


def main() -> None:
    s = sg.setup()
    dec = json.loads((sg.OUT / "decomposition.json").read_text())
    c = dec["info"]["c"]
    f = pd.read_csv(sg.OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    sg.notionals(s)
    cash = s.ctx.rf
    out = {
        "note": "post hoc diagnosis of the failed reconstruction test; no signal or verdict changed"
    }
    gated = pd.DataFrame(
        {n: (f[n] + f[f"T|{n}"]) / c[n] for n in sg.PREMIA}
    )  # unit sleeve, score on, excess over cash
    for book in ("recorded", "candidate"):
        y = f[book].dropna()
        idx = y.index
        rows = {}
        if book == "recorded":
            core = s.ctx.base["core"]
            core = core[core.index >= idx[0] - pd.Timedelta(days=40)]
            w = core * s.gate.reindex(core.index)[core.columns].fillna(0.0)
            direct = sg.engine(s, w) - cash
            rows["L0 own targets through the engine"] = direct.reindex(idx)
            held_rec = w
        path = daily_path(s, s.paths[book], idx).fillna(0.0)
        rows["L1 sleeve notional by month x trend-cut sleeves"] = (
            path * gated.reindex(idx)
        ).sum(axis=1)
        avg = pd.Series(dec["notionals"][book])
        rows["L2 average notional x trend-cut sleeves"] = (
            gated.reindex(idx) * avg
        ).sum(axis=1)
        volt = sum(avg[n] / c[n] * f[f"V|{n}"].reindex(idx) for n in sg.PREMIA)
        rows["L3 = L2 + VOLT"] = rows["L2 average notional x trend-cut sleeves"] + volt
        if book == "candidate":
            stress = avg["CREDIT"] / c["CREDIT"] * f["STRESS"].reindex(idx)
            rows["L1 + STRESS + tiers"] = sg.tiers_on(s, rows["L1 sleeve notional by month x trend-cut sleeves"] + stress)[0]  # fmt: skip
            rows["L3 + STRESS"] = rows["L3 = L2 + VOLT"] + stress
        rows["L4 plan's rebuild"] = f[f"{book}_rebuilt"].reindex(idx)
        res = {}
        for k, h in rows.items():
            d = y - h
            res[k] = {
                "r2_daily": sg.r2(y, h),
                "corr": float(y.corr(h)),
                "tracking_error": float(d.std() * np.sqrt(TD)),
                "mean_gap": float(d.mean() * TD),
                "rebuilt_mean": float(h.mean() * TD),
            }
            sg.record(f"diagnosis {book}: {k}", "ladder of diagnose.py, post hoc", f"{idx[0].date()} to 2021-12-31", {x: res[k][x] for x in ("r2_daily", "mean_gap")})  # fmt: skip
        # how much the sleeve sizes move, and with what
        p = s.paths[book]
        p = p[p.index >= idx[0] - pd.Timedelta(days=40)]
        res["notional_cv"] = (p.std() / p.mean()).to_dict()
        res["notional_total"] = {"mean": float(p.sum(axis=1).mean()), "min": float(p.sum(axis=1).min()), "max": float(p.sum(axis=1).max())}  # fmt: skip
        out[book] = res
    # the candidate, limit by limit (G137's ladder), against the rebuild from premia, trend cut and STRESS at average notional
    books = sg.load_module(sg.BEST / "books.py", "g137_books")
    from types import SimpleNamespace

    ns = SimpleNamespace(b=s.b, ctx=s.ctx, ret=s.ret)
    raw = books.parts(ns)
    key = "10|fixed|all|on"
    idx = f["candidate"].dropna().index
    avg = pd.Series(dec["notionals"]["candidate"])
    no_stress = (gated.reindex(idx) * avg).sum(axis=1)
    plain_rebuild = no_stress + avg["CREDIT"] / c["CREDIT"] * f["STRESS"].reindex(idx)
    # the switch acts on credit after the score: its size on alarm days is the credit score then, not 1
    u_cr = sg.month_ends(s, s.unit["CREDIT"])
    g_cr = (u_cr * s.gate[sg.PREMIA["CREDIT"]].reindex(u_cr.index).fillna(0.0)).sum(
        axis=1
    )
    g_day = g_cr.reindex(s.ctx.universe.index).ffill().shift(1).reindex(idx).fillna(0.0)
    gated_stress = (
        no_stress + avg["CREDIT"] / c["CREDIT"] * f["STRESS"].reindex(idx) * g_day
    )
    out["credit_score_on_alarm_days"] = float(
        g_day[f["STRESS"].reindex(idx) != 0].mean()
    )
    ladder = {}
    for label, flags in books.LADDER.items():
        base, k = books.shaped(ns, raw, key, flags[0])
        x = books.real_run(ns, k * base, True, *flags[1:])
        y = (x.daily_returns - cash).reindex(idx)
        w = x.weights[s.ctx.risky]
        ladder[label] = {
            "r2_daily_vs_rebuild": sg.r2(y, plain_rebuild),
            "r2_without_stress": sg.r2(y, no_stress),
            "r2_stress_on_scored_credit": sg.r2(y, gated_stress),
            "book_mean": float(y.mean() * TD),
            "book_vol": float(y.std() * np.sqrt(TD)),
            "gross_mean": float(w.sum(axis=1).mean()),
            "days_an_etf_over_25pct_before_cap": None,
            "largest_mean_weight": {
                t: float(v)
                for t, v in w.mean().sort_values(ascending=False).head(4).items()
            },
        }
        held_cand = w
        if label == "no limit":
            over = (w > 0.25).mean()
            ladder[label]["share_of_days_over_25pct"] = {t: float(v) for t, v in over[over > 0].sort_values(ascending=False).items()}  # fmt: skip
        sg.record(f"diagnosis candidate ladder: {label}", "G137 ladder row against the plain rebuild, post hoc", "training years", {"r2": ladder[label]["r2_daily_vs_rebuild"], "r2_without_stress": ladder[label]["r2_without_stress"], "r2_stress_on_scored_credit": ladder[label]["r2_stress_on_scored_credit"]})  # fmt: skip
    out["candidate_ladder"] = ladder
    me = s.ctx.rebal[
        (s.ctx.rebal >= idx[0] - pd.Timedelta(days=40)) & (s.ctx.rebal <= idx[-1])
    ]
    bw = pd.concat(
        {
            "recorded": held_rec.reindex(me).ffill(),
            "candidate": held_cand.reindex(s.ctx.universe.index).ffill().reindex(me),
        },
        names=["book", "date"],
    )
    bw.round(5).to_csv(
        sg.OUT / "book_weights.csv.gz", compression={"method": "gzip", "mtime": 0}
    )

    # TREND: the static part (average score held all the time) and the timing part
    split = {}
    gbar = {}
    for n, ts in sg.PREMIA.items():
        u = sg.month_ends(s, s.unit[n])
        g = s.gate[ts].reindex(u.index).fillna(0.0)
        gbar[n] = float((u * g).sum(axis=1).mean())
        static = (gbar[n] - 1) * f[n]
        timing = f[f"T|{n}"] - static
        split[n] = {
            "mean_score_notional": gbar[n],
            "static": float(static.mean() * TD),
            "timing": float(timing.mean() * TD),
            "timing_sharpe": float(timing.mean() / timing.std() * np.sqrt(TD)),
            "timing_corr_with_premium": float(timing.corr(f[n])),
        }
    tt = sum(f[f"T|{n}"] - (gbar[n] - 1) * f[n] for n in sg.PREMIA) / 6
    split["TREND timing, mean of six"] = {
        "mean": float(tt.mean() * TD),
        "sharpe": float(tt.mean() / tt.std() * np.sqrt(TD)),
        "max_dd": sg.fall(tt),
        "2008": float((1 + tt.loc["2008"]).prod() - 1),
        "2020-03": float((1 + tt.loc["2020-03"]).prod() - 1),
        "corr_with_premia": {n: float(tt.corr(f[n])) for n in sg.PREMIA},
    }
    out["trend_split"] = split

    # post hoc: the rebuild that the diagnosis supports, and its attribution (recorded: premia + trend cut at the average
    # notional; candidate: the same plus STRESS acting on credit after the score); the residual is then the limits
    def attribution(y, pieces):
        hat = pieces.sum(axis=1)
        d = y - hat
        a = {k: {"mean": float(v.mean() * TD), "share_of_mean": float(v.mean() / y.mean()), "share_of_variance": float(v.cov(y) / y.var())} for k, v in pieces.items()}  # fmt: skip
        a["residual"] = {"mean": float(d.mean() * TD), "share_of_mean": float(d.mean() / y.mean()), "share_of_variance": float(d.cov(y) / y.var())}  # fmt: skip
        return {
            "r2_daily": sg.r2(y, hat),
            "tracking_error": float(d.std() * np.sqrt(TD)),
            "attribution": a,
            "rebuilt": hat,
        }

    supported = {}
    for book in ("recorded", "candidate"):
        y = f[book].dropna()
        idx = y.index
        avg = pd.Series(dec["notionals"][book])
        pieces = {n: avg[n] / c[n] * f[n].reindex(idx) for n in sg.PREMIA}
        pieces["TREND"] = sum(
            avg[n] / c[n] * f[f"T|{n}"].reindex(idx) for n in sg.PREMIA
        )
        if book == "candidate":
            pieces["STRESS"] = (
                avg["CREDIT"]
                / c["CREDIT"]
                * f["STRESS"].reindex(idx)
                * g_day.reindex(idx)
            )
        res = attribution(y, pd.DataFrame(pieces))
        hat = res.pop("rebuilt")
        res["r2_monthly"] = sg.r2(
            y.groupby(y.index.to_period("M")).sum(),
            hat.groupby(hat.index.to_period("M")).sum(),
        )
        res["residual_mean_share"] = float((y - hat).mean() / y.mean())
        supported[book] = res
        f[f"{book}_supported"] = hat
        sg.record(f"diagnosis: supported rebuild {book}", "premia + trend cut at average notional (+ STRESS on scored credit), post hoc", "training years", {"r2_daily": res["r2_daily"], "residual_mean_share": res["residual_mean_share"]})  # fmt: skip
    out["supported_rebuild"] = supported

    # post hoc: the same PCA with TREND written as its timing part only (premia held at the average score)
    alt = f[[*sg.PREMIA, "STRESS", "VOLT", "DD"]].copy()
    alt["TREND_timing"] = tt
    alt = alt.dropna()
    for o in ("STRESS", "VOLT", "DD", "TREND_timing"):
        alt[o] = alt[o] * sg.UNIT / (alt[o].std() * np.sqrt(TD))
    e = sg.eig_view(alt.corr())
    out["pca_trend_timing"] = {k: v for k, v in e.items() if k != "loadings"}
    out["pca_trend_timing"]["loadings"] = e["loadings"].round(4).to_dict()
    sc = (alt - alt.mean()) / alt.std() @ e["loadings"]
    for book in ("recorded", "candidate"):
        y = f[book].dropna().reindex(sc.index).dropna()
        out["pca_trend_timing"][f"{book}_r2_cumulative"] = [sg.ols(y, sc.loc[y.index].iloc[:, : j + 1], True)["r2"] for j in range(sc.shape[1])]  # fmt: skip
    dec_pca = pd.DataFrame(dec["pca"]["loadings"])
    out["pc10_loadings"] = dec_pca["PC10"].to_dict()
    f[["recorded_supported", "candidate_supported"]].round(8).to_csv(
        sg.OUT / "supported.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    sg.record("diagnosis: TREND split", "static part (gbar - 1) x premium, timing = the rest", "training years", {"timing_sharpe": split["TREND timing, mean of six"]["sharpe"]})  # fmt: skip
    (sg.OUT / "diagnosis.json").write_text(json.dumps(sg.clean(out), indent=1) + "\n")
    print(json.dumps(sg.clean({b: {k: v for k, v in out[b].items() if k.startswith("L")} for b in ("recorded", "candidate")}), indent=1))  # fmt: skip
    print(json.dumps(sg.clean(split), indent=1))


if __name__ == "__main__":
    main()
