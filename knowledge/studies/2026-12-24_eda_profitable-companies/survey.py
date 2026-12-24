"""IDEA-115: the numbers and chart series of the page, saved in results.json. Descriptive only.

    python knowledge/studies/2026-12-24_eda_profitable-companies/survey.py

QUAL's average return over the market is not computed here: it is the declared look (run_looks.py, p7_detail.json).
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("idea115_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)

FALLS = 0.15  # market falls of 15% or more from the high, daily, 1993 on
RUN = "d8cba4eb"  # the recorded run of the base book: its weights are read, nothing is run


def r4(o):
    if isinstance(o, dict):
        return {str(k): r4(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [r4(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else round(float(o), 5)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (pd.Timestamp, pd.Period)):
        return str(o)[:10]
    return o


def comp(x):
    return float(100 * ((1 + x.dropna()).prod() - 1))


def se(x, on) -> float:
    """Standard error of the state's mean, percent a month, months taken as independent."""
    v = 100 * x[on].dropna()
    return float(v.std() / len(v) ** 0.5)


def states(ctx) -> dict:
    """Name -> months in the state (known or dated within the same month; nothing after it is read)."""
    m = ctx.ff["Mkt-RF"]
    idx = m.index
    mac = C.reference_months(["CPIAUCSL", "FEDFUNDS", "AAA", "BAA", "DGS10", "DFII10"])
    cpi = 100 * (mac["CPIAUCSL"] / mac["CPIAUCSL"].shift(12) - 1)
    ff3 = mac["FEDFUNDS"].diff(3)
    spread = (mac["BAA"] - mac["AAA"]).diff()
    cyc = X.nber_cycles()
    rec = X.recession_months(cyc, idx) == 1
    out = {
        "worst_market": C.worst_tenth(m),
        "best_market": m.rank(ascending=False) <= round(len(m) / 10),
        "recession": rec,
        "expansion": ~rec,
        "cpi_above_3": (cpi > 3).reindex(idx),
        "cpi_below_3": (cpi <= 3).reindex(idx),
        "fed_up": (ff3 > 0.25).reindex(idx),
        "fed_flat": (ff3.abs() <= 0.25).reindex(idx),
        "fed_down": (ff3 < -0.25).reindex(idx),
        "spread_wider": (spread >= 0.10).reindex(idx),
        "real_up": (mac["DFII10"].diff() >= 0.20).reindex(idx),
        "real_down": (mac["DFII10"].diff() <= -0.20).reindex(idx),
        "junk_rally": C.junk_months(m),
        "bonds_fell_too": ((ctx.mon["SPY"] < 0) & (ctx.mon["IEF"] < 0)).reindex(idx),
        "stocks_fell_bonds_rose": ((ctx.mon["SPY"] < 0) & (ctx.mon["IEF"] > 0)).reindex(
            idx
        ),
        "book_worst": C.worst_tenth(ctx.book.loc["2005-09":]).reindex(idx),
    }
    return {k: v.fillna(False).astype(bool) for k, v in out.items()}, mac


def falls(mkt: pd.Series, depth: float) -> pd.DataFrame:
    d = X.drawdown_table(mkt, 60)
    return d[d["depth"] <= -depth].sort_values("peak")


def main() -> None:
    ctx = C.build_context()
    ff, ffd, mon = ctx.ff, ctx.ffd, ctx.mon
    f, m = ff["RMW"], ff["Mkt-RF"]
    b, e = C.after_market(f, m)
    out: dict = {"beta_factor": b}

    # ---- inputs (P1)
    cov = {}
    for t in C.FUNDS:
        s = ctx.ret[t]
        inside = s.loc[s.first_valid_index() : s.last_valid_index()]
        cov[t] = dict(
            first=s.first_valid_index(),
            last=s.last_valid_index(),
            days=int(s.count()),
            blanks=int(inside.isna().sum()),
            zero=float((inside == 0).mean()),
        )
    out["coverage"] = cov
    out["coverage_factor"] = dict(
        months=len(ff),
        first=ff.index[0],
        last=ff.index[-1],
        days=len(ffd),
        blanks=int(ff.isna().sum().sum() + ffd.isna().sum().sum()),
    )
    dm = (1 + ffd["Mkt-RF"] + ffd["RF"]).groupby(ffd.index.to_period("M")).prod() - 1
    out["daily_adds_to_monthly"] = float((dm - (m + ff["RF"])).abs().max() * 100)
    spyd = ctx.ex["SPY"].reindex(ffd.index)
    out["spy_vs_factor_market"] = float(spyd.corr(ffd["Mkt-RF"]))
    out["spy_vs_factor_market_month"] = float(mon["SPY"].corr(m))

    # ---- distribution
    bq, aq = C.after_market(mon["QUAL"], mon["SPY"])
    aq0 = aq - aq.mean()
    dist = X.distribution_summary(
        pd.DataFrame({"factor": f, "factor_after": e, "market": m})
    )
    for c in dist.index:
        out.setdefault("dist", {})[c] = dict(
            n=dist.loc[c, "n"],
            sd=100 * dist.loc[c, "sd"],
            skew=dist.loc[c, "skew"],
            kurt=dist.loc[c, "excess_kurtosis"],
            low=100 * dist.loc[c, "min"],
            high=100 * dist.loc[c, "max"],
            jb=dist.loc[c, "jarque_bera"],
        )
    q = X.distribution_summary(aq0.dropna()).iloc[0]
    out["dist"]["qual_active_demeaned"] = dict(
        n=q["n"], sd=100 * q["sd"], skew=q["skew"], kurt=q["excess_kurtosis"]
    )
    out["hist_factor"] = [round(100 * x, 3) for x in f]
    out["hist_after"] = [round(100 * x, 3) for x in e]
    out["months"] = [str(i) for i in f.index]
    out["sigma_months"] = dict(
        beyond_3sd=int(((f - f.mean()).abs() > 3 * f.std()).sum()),
        expected=0.0027 * len(f),
        inside_1999_2002=int(
            ((f - f.mean()).abs() > 3 * f.std()).loc["1999-01":"2002-12"].sum()
        ),
    )
    rd, md = ffd["RMW"], ffd["Mkt-RF"]
    bd, ed = C.after_market(rd, md)
    out["beta_factor_daily"] = bd

    def days(s, n=5):
        lo, hi = s.nsmallest(n), s.nlargest(n)
        return dict(
            worst=[(str(i.date()), 100 * v, 100 * md.get(i, np.nan)) for i, v in lo.items()],  # fmt: skip
            best=[(str(i.date()), 100 * v, 100 * md.get(i, np.nan)) for i, v in hi.items()],  # fmt: skip
        )

    out["days_factor"] = days(rd)
    out["months_factor"] = dict(
        worst=[(str(i), 100 * v, 100 * m[i]) for i, v in f.nsmallest(5).items()],
        best=[(str(i), 100 * v, 100 * m[i]) for i, v in f.nlargest(5).items()],
    )
    out["factor_1999_2002_share_of_top20_days"] = int(
        rd.abs().nlargest(20).index.to_series().between("1999-01-01", "2002-12-31").sum()  # fmt: skip
    )

    # ---- what is left, by decade, year, equal volatility
    worst = C.worst_tenth(m)

    def book(x):
        x = x.dropna()
        s = X.scale_to_vol(x, 0.10, "M")
        w = (1 + s).cumprod()
        return C.mean_t(x) | dict(
            maxdd10=float(100 * (w / w.cummax() - 1).min()),
            worst_months10=float(100 * s[worst.reindex(s.index)].mean()),
            at10=float(1200 * s.mean()),
        )

    out["series"] = {"factor": book(f), "factor_after": book(e), "market": book(m)}
    out["decade"] = {}
    for k, (a, z) in C.STRETCH.items():
        fa, ma = f.loc[a:z], m.loc[a:z]
        bb, ee = C.after_market(fa, ma)
        out["decade"][k] = dict(
            beta=bb,
            raw=C.mean_t(fa),
            after=C.mean_t(ee),
            market=C.mean_t(ma),
            after_at10=float(1200 * X.scale_to_vol(ee, 0.10, "M").mean()),
        )
    keep = ~((f.index >= "2000-01") & (f.index <= "2002-12"))
    bb, ee = C.after_market(f[keep], m[keep])
    out["without_2000_02"] = dict(
        beta=bb, raw=C.mean_t(f[keep]), after=C.mean_t(ee), at10=book(ee)
    )
    out["only_2000_02"] = dict(
        raw=C.mean_t(f[~keep]), after=C.mean_t(C.after_market(f[~keep], m[~keep])[1])
    )
    # the factor's other big stretch is one year, 2021: how much is left without it (second reader, post hoc)
    no21 = f.index.year != 2021
    since = f.index >= "2013-07"
    out["without_2021"] = {
        k: C.mean_t(C.after_market(f[on], m[on])[1])
        for k, on in {
            "all": no21,
            "and_2000_02": no21 & keep,
            "since_2013_07": no21 & since,
        }.items()
    }
    out["years"] = {
        str(y): dict(
            raw=comp(f[f.index.year == y]),
            after=float(100 * e[e.index.year == y].sum()),
            market=comp(m[m.index.year == y]),
            n=int((f.index.year == y).sum()),
        )
        for y in sorted(set(f.index.year))
    }
    full5 = X.ols_nw(f, ff[["Mkt-RF", "SMB", "HML", "CMA", "Mom"]], C.NW)
    out["factor_on_all"] = dict(
        coef=full5["coef"], t=full5["t"], r2=full5["r2"], n=full5["n"]
    )
    out["factor_since_2013_08"] = C.mean_t(f.loc["2013-08":])
    out["factor_corr"] = {
        k: float(f.corr(ff[k])) for k in ["Mkt-RF", "SMB", "HML", "CMA", "Mom"]
    }
    out["after_corr"] = {
        k: float(e.corr(ff[k])) for k in ["Mkt-RF", "SMB", "HML", "CMA", "Mom"]
    }

    # ---- states of the same month
    st, mac = states(ctx)
    out["states"] = {
        k: dict(
            factor=C.state_row(f, on) | dict(se=se(f, on)),
            after=C.state_row(e, on) | dict(se=se(e, on)),
            market=C.state_row(m, on),
        )
        for k, on in st.items()
    }
    out["rec_each"] = {
        f"{r.peak}..{r.trough}": dict(
            factor=comp(f.loc[r.peak + 1 : r.trough]),
            after=float(100 * e.loc[r.peak + 1 : r.trough].sum()),
            market=comp(m.loc[r.peak + 1 : r.trough]),
            n=len(f.loc[r.peak + 1 : r.trough]),
        )
        for r in X.nber_cycles().itertuples()
        if r.peak.year >= 1993
    }
    on = st["recession"]
    no01 = on & ~((f.index >= "2000-01") & (f.index <= "2002-12"))
    out["recession_without_2001"] = dict(
        factor=C.state_row(f, no01), after=C.state_row(e, no01)
    )
    w01 = worst & ~((f.index >= "2000-01") & (f.index <= "2002-12"))
    out["worst_without_2000_02"] = dict(
        factor=C.state_row(f, w01), after=C.state_row(e, w01)
    )
    # the same 28 months, with the beta measured without those three years: the answer hangs on this choice
    own = C.state_row(ee, w01[keep])
    own["se"] = float(100 * ee[w01[keep]].std() / w01.sum() ** 0.5)
    out["worst_without_2000_02_own_beta"] = own
    junk = st["junk_rally"]
    out["junk_list"] = [
        (str(i), 100 * m[i], 100 * f[i], 100 * e[i]) for i in f.index[junk]
    ]

    # ---- falls of the market, day by day
    fl = falls(ffd["Mkt-RF"] + ffd["RF"], FALLS)
    out["falls"] = []
    for r in fl.itertuples():
        seg = slice(r.peak + pd.Timedelta(days=1), r.trough)
        row = dict(
            peak=r.peak, trough=r.trough, market=100 * r.depth, factor=comp(rd.loc[seg])
        )
        row["after"] = float(100 * ed.loc[seg].sum())
        if r.recovery is not pd.NaT and pd.notna(r.recovery):
            back = slice(r.trough + pd.Timedelta(days=1), r.recovery)
            row |= dict(
                recovery=r.recovery,
                back_market=comp((md + ffd["RF"]).loc[back]),
                back_factor=comp(rd.loc[back]),
                back_after=float(100 * ed.loc[back].sum()),
            )
        out["falls"].append(row)
    # QUAL, SPY and SPY at QUAL's beta in the falls of SPY since the fund exists (10% or more)
    exd = ctx.ex[["QUAL", "SPY"]].dropna()
    bqd, _ = C.after_market(exd["QUAL"], exd["SPY"])
    out["beta_qual_daily"] = bqd
    spy = ctx.ret["SPY"].loc[ctx.ret["QUAL"].first_valid_index() :]
    out["fund_falls"] = []
    for r in falls(spy, 0.10).itertuples():
        seg = slice(r.peak + pd.Timedelta(days=1), r.trough)
        out["fund_falls"].append(
            dict(
                peak=r.peak,
                trough=r.trough,
                SPY=comp(ctx.ret["SPY"].loc[seg]),
                QUAL=comp(ctx.ret["QUAL"].loc[seg]),
                SPY_beta=comp(bqd * ctx.ex["SPY"].loc[seg] + ctx.cash.loc[seg]),
                USMV=comp(ctx.ret["USMV"].loc[seg]),
            )
        )

    # ---- what QUAL is made of
    out["qual"] = dict(
        full=C.loading_table(ctx),
        before_2015_09=C.loading_table(ctx, window=("2013-08", "2015-08")),
        after_2015_09=C.loading_table(ctx, window=("2015-09", "2025-07")),
        to_2019=C.loading_table(ctx, window=("2013-08", "2019-12")),
        from_2020=C.loading_table(ctx, window=("2020-01", "2025-07")),
    )
    mon10 = C.to_months(ctx.ret, 10).sub(
        C.to_months(ctx.cash.to_frame("c"), 10)["c"], axis=0
    )
    d10 = ffd.copy()
    ff10 = C.to_months(d10, 10)
    out["qual"]["months_from_10th"] = C.loading_table(ctx, mon=mon10, ff=ff10)
    x = ffd[["RMW", "SMB", "HML"]].join(ctx.ex["SPY"], how="inner")
    x = x[["SPY", "RMW", "SMB", "HML"]].dropna()
    y = ctx.ex["QUAL"].dropna()
    x = x.loc[x.index.intersection(y.index)]
    dd = C.fit(y.loc[x.index], x, 5)
    out["qual"]["daily"] = dict(
        n=dd["n"],
        coef=dd["coef"],
        t=dd["t"],
        r2_all=dd["r2"],
        r2_market=C.fit(y.loc[x.index], x[["SPY"]], 5)["r2"],
    )
    out["tech"] = dict(
        full=C.tech_table(ctx),
        before=C.tech_table(ctx, ("2013-08", "2015-08")),
        after=C.tech_table(ctx, ("2015-09", "2025-07")),
    )
    out["funds"] = {
        t: C.loading_table(ctx, t) for t in ["QUAL", "USMV", "SCHD", "XLP", "XLK"]
    }
    same = ("2013-08", "2025-07")
    out["funds_same_months"] = {
        t: C.loading_table(ctx, t, window=same)
        for t in ["QUAL", "USMV", "SCHD", "XLP", "XLK"]
    }
    wt = C.worst_tenth(mon["SPY"].loc["2013-08":"2025-07"])
    out["funds_worst"] = {}
    for t in ["QUAL", "USMV", "SCHD", "XLP", "XLK"]:
        y0, x0 = mon[t].loc[same[0] : same[1]], mon["SPY"].loc[same[0] : same[1]]
        bt = float(y0.cov(x0) / x0.var())
        gap = y0 - bt * x0
        out["funds_worst"][t] = dict(
            beta=bt,
            n=int(wt.sum()),
            fund=float(100 * y0[wt].mean()),
            same_beta=float(100 * bt * x0[wt].mean()),
            gap_mean=float(100 * gap[wt].mean()),
            gap_median=float(100 * gap[wt].median()),
            better=float((gap[wt] > 0).mean()),
        )
    # rolling: beta of QUAL to SPY (252 sessions) and its loading on the factor (36 months)
    rb = X.rolling_betas(ctx.ex["QUAL"], ctx.ex[["SPY"]], 252)["SPY"]
    rb = rb.iloc[::21]
    out["rolling_beta"] = dict(
        x=[str(i.date()) for i in rb.index], y=[round(v, 4) for v in rb]
    )
    x36 = pd.concat([mon["SPY"], ff[["RMW", "SMB", "HML"]]], axis=1).dropna()
    rl = X.rolling_betas(mon["QUAL"], x36, 36)["RMW"]
    out["rolling_loading"] = dict(
        x=[str(i.to_timestamp("M").date()) for i in rl.index],
        y=[round(v, 4) for v in rl],
    )
    # active returns against each other (demeaned)
    act = pd.DataFrame(
        {t: C.active(ctx, t)[1] for t in ["QUAL", "USMV", "SCHD", "XLP", "XLK"]}
    ).loc[same[0] :]
    out["active_corr"] = act.corr()["QUAL"].to_dict()
    out["active_vol"] = (100 * 12**0.5 * act.std()).to_dict()

    # ---- other assets, macro
    oth = mon[["IEF", "TLT", "GLD", "GSG"]].copy()
    usd = C.research.load(
        "fred", ["DTWEXBGS"], "2006-01-01", C.cutoff(), C.cutoff()
    ).set_index("reference_date")["value"]
    usd.index = pd.to_datetime(usd.index)
    usd = usd.groupby(usd.index.to_period("M")).last()
    oth["dollar"] = usd.pct_change()
    oth["stocks"] = m
    oth = oth.reindex(f.index)
    out["other"] = {
        k: dict(
            n=int((f * oth[k]).count()),
            factor=float(f.corr(oth[k])),
            after=float(e.corr(oth[k])),
            factor_in_worst=float(f[worst].corr(oth[k][worst])),
            other_in_worst=float(100 * oth[k][worst].mean()),
            n_worst=int(oth[k][worst].count()),
        )
        for k in oth
    }
    dm_ = pd.DataFrame(
        {
            "spread": (mac["BAA"] - mac["AAA"]).diff(),
            "real": mac["DFII10"].diff(),
            "nominal": mac["DGS10"].diff(),
            "cpi": 100 * (mac["CPIAUCSL"] / mac["CPIAUCSL"].shift(12) - 1),
        }
    )
    out["macro_corr"] = {
        k: dict(
            n=int((f * dm_[k]).count()),
            factor=float(f.corr(dm_[k])),
            after=float(e.corr(dm_[k])),
        )
        for k in dm_
    }
    # only k >= 0: the factor first, the spread (not a traded return) later
    out["factor_then_spread"] = {
        name: [float(v) for v in X.lead_lag_corr(s, dm_["spread"], range(0, 7))["corr"]]
        for name, s in (("factor", f), ("market", m))
    }

    # ---- the base book
    bk = C.book_months(ctx)
    wb = bk[C.worst_tenth(bk["book"])].sort_values("book")
    out["book_worst"] = [
        dict(month=str(i), book=r.book, SPY=r.SPY_beta, QUAL=r.QUAL, IEF=r.IEF)
        for i, r in wb.iterrows()
    ]
    root = Path(os.environ.get("IBKR_SHARED_ROOT", HERE.parents[2]))
    w = pd.read_parquet(root / f"data/backtest_runs/{RUN}/weights.parquet").set_index("date")  # fmt: skip
    w.index = pd.to_datetime(w.index)
    volb = 100 * 12**0.5 * float(ctx.book.loc["2005-09":].std())
    us = w["SPY"]
    out["book"] = dict(
        SPY_mean=float(100 * us.mean()),
        SPY_max=float(100 * us.max()),
        all_stocks=float(
            100 * w[["SPY", "IWM", "EFA", "EEM", "EWJ"]].sum(axis=1).mean()
        ),  # fmt: skip
        SPY_mean_2014=float(100 * us.loc["2014-01":].mean()),
        vol=volb,
        last=str(w.index[-1].date()),
    )
    full = out["qual"]["full"]
    lo, avg, avg13 = (
        full["coef"]["RMW"],
        out["series"]["factor"]["mean"],
        out["factor_since_2013_08"]["mean"],
    )
    out["prize"] = dict(
        loading=lo,
        factor_mean=avg,
        factor_mean_2013=avg13,
        a_year=lo * avg,
        a_year_2013=lo * avg13,
        # QUAL is compared with SPY at the same beta, so what it is owed is the factor after the market
        a_year_after_market=lo * out["series"]["factor_after"]["mean"],
        in_book_after_market=lo
        * out["series"]["factor_after"]["mean"]
        * out["book"]["SPY_mean"]
        / 100,
        in_book=lo * avg * out["book"]["SPY_mean"] / 100,
        in_book_at_10=lo * avg * out["book"]["SPY_mean"] / 100 * 10 / volb,
        whole_fund_in_60_40=lo * avg * 0.6,
    )
    # one worked example, the spring of 2020
    a, z = "2020-02-20", "2020-03-23"
    out["example"] = {t: comp(ctx.ret[t].loc[a:z]) for t in ["SPY", "QUAL", "USMV"]} | {
        "factor": comp(rd.loc[a:z])
    }
    # chart lines: factor and factor after the market, both at 10% volatility, monthly drawdown
    (HERE / "results.json").write_text(json.dumps(r4(out), indent=1) + "\n")
    slim = {k: v for k, v in r4(out).items() if k not in ("hist_factor", "hist_after", "months", "rolling_beta", "rolling_loading")}  # fmt: skip
    print(json.dumps(slim))


if __name__ == "__main__":
    main()
