"""Numbers of the equity-fund exploration (G279, 2026-12-23): the pool six screened cards rank or time.

Panels as in ``exploration_plan.md``, committed before this file was run. Description only. No return after a ranking or
signal date is computed. The six signals are read from the saved ``scores.parquet`` of the recorded runs and never
evaluated again. Every series is cut at 2025-09-30 when it is loaded; the saved runs end 2025-03-25.

Run: PYTHONPATH=. python knowledge/studies/2026-12-23_exploration_equity-funds-ranked/exploration.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_path
from knowledge.shared.eda import explore as ex
from knowledge.shared.eda.data import cutoff, load_etf_panel

HERE = Path(__file__).resolve().parent
OUT = HERE / "results.json"
LAST = pd.Period("2025-09", "M")
MAIN = pd.Period("2001-01", "M")

NAMES = {
    "SPY": "美国大公司",
    "QUAL": "美国高质量",
    "USMV": "美国低波动",
    "IWD": "美国大盘价值",
    "IWM": "美国小公司",
    "IWN": "美国小盘价值",
    "IWO": "美国小盘成长",
    "EFA": "美加以外发达国家",
    "EEM": "新兴市场",
    "VGK": "欧洲",
    "EWU": "英国",
    "EWG": "德国",
    "EWQ": "法国",
    "EWL": "瑞士",
    "EWI": "意大利",
    "EWP": "西班牙",
    "EWJ": "日本",
    "EWA": "澳大利亚",
    "EWC": "加拿大",
    "EWH": "香港",
    "EWS": "新加坡",
    "FXI": "中国大盘",
    "EWT": "台湾",
    "EWY": "韩国",
    "INDA": "印度",
    "VNM": "越南",
    "EIDO": "印度尼西亚",
    "EWZ": "巴西",
    "EWW": "墨西哥",
    "EZA": "南非",
    "KSA": "沙特",
}
FUNDS = list(NAMES)
GROUPS = {
    "美国大盘": ["SPY", "QUAL", "USMV", "IWD"],
    "美国小盘": ["IWM", "IWN", "IWO"],
    "欧洲": ["EWU", "EWG", "EWQ", "EWL", "EWI", "EWP"],
    "日本": ["EWJ"],
    "资源型发达": ["EWA", "EWC"],
    "香港新加坡": ["EWH", "EWS"],
    "新兴亚洲": ["FXI", "EWT", "EWY", "INDA", "VNM", "EIDO"],
    "其他新兴": ["EWZ", "EWW", "EZA", "KSA"],
}
LONG = ["SPY", "EWJ", "EWW", "EWC", "EWU", "EWG", "EWQ", "EWL", "EWA", "EWH", "EWS", "EWI", "EWP"]  # fmt: skip
CORE = ["SPY", "IWM", "EFA", "EEM", "EWJ", "VGK", "INDA", "QUAL", "USMV", "IWD", "IWN", "IWO"]  # fmt: skip
COUNTRY = ["SPY", "EWJ", "INDA", "FXI", "EWT", "EWY", "EWZ", "EWW", "EWC", "EWU", "EWG", "EWQ", "EWL", "EWA", "EWH", "EZA", "EWS", "EWI", "EWP", "VNM", "KSA", "EIDO"]  # fmt: skip
PERIODS = {
    "2001–2009": ("2001-01", "2009-12"),
    "2010–2019": ("2010-01", "2019-12"),
    "2020–2025": ("2020-01", "2025-09"),
}
CRISES = [("2008-09", "2009-03"), ("2020-02", "2020-04")]
# first and last move of each Federal Reserve cycle: the dates checked in the Treasury exploration of 2026-12-22
HIKES = [("2004-06", "2006-06"), ("2015-12", "2018-12"), ("2022-03", "2023-07")]
CUTS = [("2001-01", "2003-06"), ("2007-09", "2008-12"), ("2019-07", "2020-03"), ("2024-09", "2025-09")]  # fmt: skip
RUNS = {
    "006": "rebalance_flow_6040_idea006",
    "051": "dollar_trend_idea051",
    "054": "oil_shock_idea054",
    "055": "oil_beta_diffusion_idea055",
    "056": "seasonality_xs_idea056",
    "062": "lt_reversal_country_idea062",
}
RANKED = ("055", "056", "062")
#: IDEA-051 read the weekly dollar index before its release; its scores and book with the right days (G302, 2026-12-27)
MENDED = {"051": HERE.parent / "2026-12-24_what_gets_in"}


# ------------------------------------------------------------------------------------------------------------ readers
def fred(sid: str, start: str = "1995-01-01") -> pd.Series:
    p = shared_path("data_lake/clean/fred/macro/global/native", f"series_id={sid}")
    d = pd.read_parquet(p / "part-000.parquet")
    s = pd.Series(d["value"].astype(float).to_numpy(), pd.to_datetime(d["date"]))
    s = s.sort_index()
    return s[(s.index >= start) & (s.index <= cutoff())].dropna()


def philly() -> pd.Series:
    """The last value published by the cutoff for each month (Philadelphia Fed, general activity, adjusted)."""
    p = shared_path(
        "data_lake/clean/fred/macro/alfred_us/native", "series_id=GACDFSA066MSFRBPHI"
    )
    d = pd.read_parquet(p / "part-000.parquet")
    d = d[(d["realtime_start"] <= cutoff()) & (d["date"] >= "1995-01-01")]
    d = d.sort_values(["date", "realtime_start"]).groupby("date")["value"].last()
    d.index = pd.PeriodIndex(d.index, freq="M")
    return d[d.index <= LAST].astype(float)


def month_end(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).last()


def monthly(daily: pd.DataFrame) -> pd.DataFrame:
    """Whole months only: a fund's first month counts when it traded from the month's first session on."""
    per = daily.index.to_period("M")
    m = (1 + daily).groupby(per).prod(min_count=1) - 1
    sessions = daily.notna().groupby(per).sum()
    full = pd.Series(1, index=daily.index).groupby(per).sum()
    m = m.where(sessions.ge(full - 3, axis=0))
    return m[m.index <= LAST]


def saved(card: str, rel: str) -> Path:
    d = sorted(shared_path("data/signal_runs", RUNS[card]).iterdir())
    return [p for p in d if p.is_dir()][0] / rel


def scores(card: str) -> pd.DataFrame:
    if card in MENDED:
        sys.path.insert(0, str(MENDED[card]))
        import correct_051

        s = correct_051.scores_twice(saved(card, "."))[1]
    else:
        s = pd.read_parquet(saved(card, "stages/03_scores/scores.parquet"))
    return s[s.index <= cutoff()].dropna(how="all")


def book(card: str, which: str) -> pd.DataFrame:
    """One saved daily book of a recorded run; for a mended card its signal book is the corrected one."""
    if card in MENDED and which == "signal":
        f = MENDED[card] / "results/idea051_corrected_long_short.csv.gz"
        return pd.read_csv(f, index_col=0, parse_dates=True)
    return pd.read_parquet(saved(card, f"stages/05_portfolio/portfolio_{which}.parquet"))  # fmt: skip


# ------------------------------------------------------------------------------------------------------------ helpers
def without_crises(x):
    keep = pd.Series(True, index=x.index)
    for a, b in CRISES:
        keep[(x.index >= pd.Period(a, "M")) & (x.index <= pd.Period(b, "M"))] = False
    return x[keep]


def between(x, a, b):
    return x[(x.index >= pd.Period(a, "M")) & (x.index <= pd.Period(b, "M"))]


def in_any(index, spans) -> pd.Series:
    f = pd.Series(False, index=index)
    for a, b in spans:
        f |= (index >= pd.Period(a, "M")) & (index <= pd.Period(b, "M"))
    return f


def mean_corr(c: pd.DataFrame) -> float:
    v = c.to_numpy()
    return float(np.nanmean(v[np.triu_indices(len(v), 1)]))


def first_pc(r: pd.DataFrame) -> float:
    w = np.linalg.eigvalsh(r.corr().to_numpy())
    return float(w[-1] / w.sum())


def nw_corr(x: pd.Series, y: pd.Series) -> dict:
    d = pd.concat([x.rename("x"), y.rename("y")], axis=1).dropna()
    z = (d - d.mean()) / d.std()
    fit = ex.ols_nw(z["y"], z[["x"]], 3)
    return {"corr": fit["coef"]["x"], "t": fit["t"]["x"], "n": fit["n"]}


def stats(x: pd.Series) -> dict:
    x = x.dropna()
    return {"mean": x.mean(), "median": x.median(), "n": len(x)}


def max_dd(r: pd.Series) -> dict:
    """From month-end values; the starting value counts as a first high."""
    w = (1 + r.dropna()).cumprod()
    dd = w / w.cummax().clip(lower=1.0) - 1
    low = dd.idxmin()
    return {"depth": dd.min(), "from": w[:low].idxmax(), "to": low}


def thirds(r: pd.DataFrame) -> pd.Series:
    """Best third minus worst third of the same month, sorted by that month's own return."""

    def one(x):
        x = x.dropna().sort_values()
        k = max(1, round(len(x) / 3))
        return x.iloc[-k:].mean() - x.iloc[:k].mean() if len(x) >= 6 else np.nan

    return r.apply(one, axis=1)


def ends(x: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """1 where a fund is in the top (bottom) third of its row, else 0, blank without a value. Both ends hold the same
    number of funds, round(n / 3), as in ``thirds``: a share above 2/3 of the rank would hold 8 of 22 at the top and 7 at
    the bottom."""
    rk, n = x.rank(axis=1), x.notna().sum(axis=1)
    k = (n / 3).round()
    top, low = rk.gt(n - k + 1e-9, axis=0), rk.le(k + 1e-9, axis=0)
    return top.where(x.notna()).astype(float), low.where(x.notna()).astype(float)


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, pd.DataFrame):
        return {"index": clean(list(x.index)), "columns": clean(list(x.columns)), "values": clean(x.to_numpy().tolist())}  # fmt: skip
    if isinstance(x, pd.Series):
        return {"index": clean(list(x.index)), "values": clean(x.tolist())}
    if isinstance(x, pd.Timestamp):
        return str(x.date())
    if isinstance(x, pd.Period):
        return str(x)
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return round(float(x), 6) if np.isfinite(x) else None
    return x


# ------------------------------------------------------------------------------------------------------------ data
def load() -> dict:
    ret = load_etf_panel(FUNDS + ["IEF", "GLD", "USO"], start="1993-01-01")["ret"]
    m = monthly(ret)
    f = m[FUNDS]
    pool = f.mean(axis=1).where(f.notna().sum(axis=1) >= 6)
    groups = pd.DataFrame({g: f[c].mean(axis=1) for g, c in GROUPS.items()})
    cash = (fred("DTB3") / 1200).groupby(lambda d: d.to_period("M")).mean()
    return {
        "ret": ret,
        "m": m,
        "f": f,
        "pool": pool,
        "groups": groups,
        "cash": cash,
        "rec": ex.recession_months(ex.nber_cycles(), f.index).astype(bool),
    }


# ------------------------------------------------------------------------------------------------------------ panels
def s1_alike(D) -> dict:
    f, m, pool = D["f"], D["m"], D["pool"]
    last10 = between(f, "2015-10", "2025-09")
    corr = last10.corr()
    long = between(f[LONG], "1996-04", "2025-09")
    out = {
        "corr31": corr,
        "corr31_mean": mean_corr(corr),
        "corr31_months": len(last10.dropna()),
        "group_corr": between(D["groups"], "2001-01", "2025-09").corr(),
    }
    pairs = corr.where(np.triu(np.ones(corr.shape, bool), 1)).stack()
    out["pairs_high"] = [(a, b, v) for (a, b), v in pairs.nlargest(6).items()]
    out["pairs_low"] = [(a, b, v) for (a, b), v in pairs.nsmallest(6).items()]
    out["average_of_fund"] = (
        (corr.sum() - 1) / (len(corr) - 1)
    ).sort_values()  # with the other 30
    rows = {}
    for k, (a, b) in {"全部": ("1996-04", "2025-09"), "1996–2000": ("1996-04", "2000-12"), **PERIODS}.items():  # fmt: skip
        x = between(long, a, b)
        y = without_crises(x)
        rows[k] = {
            "n": len(x),
            "corr": mean_corr(x.corr()),
            "pc1": first_pc(x),
            "corr_no_crisis": mean_corr(y.corr()),
            "pc1_no_crisis": first_pc(y),
        }
    out["long_by_period"] = rows
    for k, c in {"core12": CORE, "country22": COUNTRY}.items():
        x = f[c].dropna()
        out[k] = {"start": x.index[0], "n": len(x), "corr": mean_corr(x.corr()), "pc1": first_pc(x), "pc1_no_crisis": first_pc(without_crises(x))}  # fmt: skip
        rel = x.sub(x.mean(axis=1), axis=0)
        w = np.linalg.eigvalsh(rel.corr().to_numpy())[::-1]
        out[k]["relative_pcs"] = list(w[:4] / w.sum())
        out[k]["effective"] = 1 / np.sum((w / w.sum()) ** 2)
        full = np.linalg.eigvalsh(x.corr().to_numpy())
        out[k]["effective_raw"] = 1 / np.sum((full / full.sum()) ** 2)
    roll = {}
    for i in range(36, len(long) + 1):
        x = long.iloc[i - 36 : i]
        roll[x.index[-1]] = {"pc1": first_pc(x), "corr": mean_corr(x.corr())}
    out["rolling"] = pd.DataFrame(roll).T
    r2 = {}
    for t in FUNDS:
        others = f[[c for c in FUNDS if c != t]].mean(axis=1)
        d = pd.concat([m[t], others.rename("o")], axis=1).dropna()
        d = d[d.index >= MAIN]
        b = np.polyfit(d["o"], d[t], 1)[0]
        r2[t] = {"beta": b, "r2": d.corr().iloc[0, 1] ** 2, "n": len(d), "start": d.index[0]}  # fmt: skip
    out["market"] = r2
    out["pool_months"] = {"n": int(pool.notna().sum()), "first": pool.first_valid_index()}  # fmt: skip
    return out


def s2_spread(D) -> dict:
    f, rec = D["f"], D["rec"]
    ctry = f[COUNTRY].where(f[COUNTRY].notna().sum(axis=1) >= 13)
    ctry = between(ctry, "1996-04", "2025-09")
    sd, gap = ctry.std(axis=1), thirds(ctry)
    pool = ctry.mean(axis=1)
    vix = fred("VIXCLS").groupby(lambda d: d.to_period("M")).mean().reindex(sd.index)
    third = pd.qcut(vix, 3, labels=["低", "中", "高"])
    worst = pool <= pool.quantile(0.10)
    best = pool >= pool.quantile(0.90)
    long_gap = thirds(between(f[LONG], "1996-04", "2025-09"))
    out = {
        "gap": gap,
        "gap13": long_gap,
        "sd": sd,
        "n_funds": ctry.notna().sum(axis=1),
        "states": {},
    }
    r = rec.reindex(sd.index)
    for k, mask in {
        "全部": pd.Series(True, index=sd.index),
        "衰退": r,
        "不在衰退": ~r,
        "池子最差十分之一的月": worst,
        "池子最好十分之一的月": best,
        "其余的月": ~(worst | best),
        "恐慌指数低": third == "低",
        "恐慌指数中": third == "中",
        "恐慌指数高": third == "高",
    }.items():
        out["states"][k] = {"gap": stats(gap[mask]), "sd": stats(sd[mask]), "same13": stats(long_gap[mask]), "same13_since_2001": stats(between(long_gap[mask], "2001-01", "2025-09"))}  # fmt: skip
    out["by_period"] = {
        k: {
            "country": stats(between(gap, a, b)),
            "long13": stats(between(long_gap, a, b)),
            "core12": stats(between(thirds(f[CORE].dropna()), a, b)),
        }  # fmt: skip
        for k, (a, b) in {"1996–2000": ("1996-04", "2000-12"), **PERIODS}.items()
    }
    us = between(thirds(f[CORE].dropna()), "2013-08", "2025-09")
    out["core_vs_country"] = {
        "core12": stats(us),
        "country": stats(gap.reindex(us.index)),
    }
    top = gap.nlargest(10)
    out["widest"] = [
        {
            "month": p,
            "gap": v,
            "pool": pool[p],
            "pool31": D["pool"][p],
            "best": ctry.loc[p].idxmax(),
            "best_r": ctry.loc[p].max(),
            "worst": ctry.loc[p].idxmin(),
            "worst_r": ctry.loc[p].min(),
        }  # fmt: skip
        for p, v in top.items()
    ]
    size = {"with_abs_pool": gap.corr(pool.abs(), method="spearman"), "with_vix": gap.corr(vix, method="spearman"), "n": len(gap)}  # fmt: skip
    x = without_crises(pd.concat([gap, pool.abs(), vix], axis=1))
    size["with_abs_pool_no_crisis"] = x.iloc[:, 0].corr(x.iloc[:, 1], method="spearman")
    size["with_vix_no_crisis"] = x.iloc[:, 0].corr(x.iloc[:, 2], method="spearman")
    size["same_sd_autocorr_1"] = gap.autocorr(1)
    out["relation"] = size
    # the same read on windows that end on the 10th session of a month instead of its last one
    lr = np.log1p(D["ret"][COUNTRY]).loc["1996-04-01":]
    pos = lr.groupby(lr.index.to_period("M")).cumcount()
    win = np.expm1(lr.rolling(21, min_periods=19).sum())
    mid = win[(pos == 9).to_numpy()]
    mid = thirds(mid.where(mid.notna().sum(axis=1) >= 13))
    out["mid_month"] = {"month_end": stats(gap), "tenth_session": stats(mid)}
    # who is best and worst how often, against an even split
    top, low = ends(ctry)
    rel = ctry.sub(pool, axis=0)
    # the same count after each fund's gap to the pool is divided by its own standard deviation (whole window, display only)
    top_s, low_s = ends(rel / rel.std())
    out["ends"] = {t: {"n": int(ctry[t].notna().sum()), "top": top[t].mean(), "bottom": low[t].mean(), "top_scaled": top_s[t].mean(), "bottom_scaled": low_s[t].mean()} for t in COUNTRY}  # fmt: skip
    both = top.mean() + low.mean()
    out["ends_vs_own_swing"] = {"rank_corr": rel.std().corr(both, method="spearman"), "even_share": top.sum().sum() / top.notna().sum().sum()}  # fmt: skip
    return out


def s3_shape(D) -> dict:
    f = between(D["f"], "2001-01", "2025-09")
    pool = f.mean(axis=1)
    rel = f.sub(pool, axis=0)
    flat = rel.stack()
    daily = D["ret"][FUNDS].mean(axis=1).loc["2001-01-01":]
    out = {"dist": {}, "hist": {}}
    for k, x in {"池子平均": pool, "单只基金减池子平均": flat, "池子平均（日）": daily}.items():
        d = ex.distribution_summary(x.reset_index(drop=True).rename("x")).loc["x"]
        z = (x - x.mean()) / x.std()
        out["dist"][k] = {**d.to_dict(), "beyond3": int((z.abs() > 3).sum()), "normal3": 0.0027 * len(z), "below3": int((z < -3).sum())}  # fmt: skip
        h, e = np.histogram(z.clip(-5, 5), bins=np.arange(-5, 5.01, 0.5))
        out["hist"][k] = {"edges": list(e), "share": list(h / len(z))}
    out["fund"] = ex.distribution_summary(f)
    out["worst_days"] = daily.nsmallest(8)
    out["best_days"] = daily.nlargest(8)
    out["worst_months"] = pool.nsmallest(8)
    out["best_months"] = pool.nlargest(8)
    out["rel_low"] = [(p, t, v) for (p, t), v in flat.nsmallest(8).items()]
    out["rel_high"] = [(p, t, v) for (p, t), v in flat.nlargest(8).items()]
    big = flat[(flat - flat.mean()).abs() > 3 * flat.std()]
    out["big_by_fund"] = big.groupby(level=1).size().sort_values(ascending=False)
    return out


def without_pool(x: pd.Series, pool: pd.Series) -> pd.Series:
    """What is left of x after its straight-line relation with the pool is taken out."""
    d = pd.concat([x.rename("x"), pool.rename("p")], axis=1).dropna()
    b, a = np.polyfit(d["p"], d["x"], 1)
    return d["x"] - a - b * d["p"]


def macro(D) -> pd.DataFrame:
    cpi = month_end(fred("CPIAUCSL", "1995-01-01"))
    usd = month_end(fred("DTWEXBGS", "2006-01-01"))
    return pd.DataFrame(
        {
            "制造业调查变动": philly().diff(),
            "通胀变动": ((cpi / cpi.shift(12) - 1) * 100).diff(),
            "十年名义利率变动": month_end(fred("DGS10")).diff(),
            "十年实际利率变动": month_end(fred("DFII10", "2003-01-01")).diff(),
            "美元涨跌": np.log(usd).diff(),
            "油价基金涨跌": D["m"]["USO"],
            "信用利差变动": (fred("BAA") - fred("AAA")).groupby(lambda d: d.to_period("M")).last().diff(),  # fmt: skip
        }
    )


def s4_macro(D) -> dict:
    g = between(D["groups"], "2001-01", "2025-09")
    pool = D["pool"].reindex(g.index)
    rel = g.sub(pool, axis=0)
    X = macro(D).reindex(g.index)
    out = {"rel": {}, "rel_no_crisis": {}, "pool": {}, "pool_no_crisis": {}}
    for x in X:
        out["pool"][x] = nw_corr(X[x], pool)
        out["pool_no_crisis"][x] = nw_corr(without_crises(X[x]), without_crises(pool))
        out["rel"][x] = {c: nw_corr(X[x], rel[c]) for c in rel}
        out["rel_no_crisis"][x] = {c: nw_corr(without_crises(X[x]), without_crises(rel[c])) for c in rel}  # fmt: skip
    # US funds move less than the pool, and the pool falls when the dollar rises: how much of the dollar row is only that?
    usd = pd.concat([X["美元涨跌"].rename("u"), pool.rename("p")], axis=1).dropna()
    calm = without_crises(usd)
    out["usd_given_pool"] = {
        k: {
            c: nw_corr(
                without_pool(z["u"], z["p"]),
                without_pool(rel[c].reindex(z.index), z["p"]),
            )
            for c in rel
        }  # fmt: skip
        for k, z in (("all", usd), ("no_crisis", calm))
    }
    for k in ("rel", "rel_no_crisis"):
        t = [abs(v["t"]) for row in out[k].values() for v in row.values()]
        out[k + "_count"] = {"cells": len(t), "over2": sum(x > 2 for x in t)}
    cpi = month_end(fred("CPIAUCSL", "1995-01-01"))
    yoy = ((cpi / cpi.shift(12) - 1) * 100).reindex(g.index)
    ph = philly().reindex(g.index)
    st = {
        "衰退": D["rec"].reindex(g.index),
        "不在衰退": ~D["rec"].reindex(g.index),
        "通胀低于 2%": yoy < 2,
        "通胀 2% 到 3%": (yoy >= 2) & (yoy < 3),
        "通胀高于 3%": yoy >= 3,
        "制造业调查低于零": ph < 0,
        "制造业调查高于零": ph >= 0,
        "加息期": in_any(g.index, HIKES),
        "降息期": in_any(g.index, CUTS),
    }
    out["states"] = {
        k: {
            "n": int(v.sum()),
            "pool": stats(pool[v]),
            "groups": {c: stats(rel[c][v]) for c in rel},
        }  # fmt: skip
        for k, v in st.items()
    }
    return out


def s5_turns(D) -> dict:
    idx = (1 + D["groups"]).cumprod()
    first = {g: D["groups"][g].first_valid_index() for g in D["groups"]}
    out = {}
    ph = philly()
    sp = (fred("BAA") - fred("AAA")).groupby(lambda d: d.to_period("M")).last()
    for _, c in ex.nber_cycles().iterrows():
        p, t = c["peak"], c["trough"]
        if p < pd.Period("2001-01", "M"):
            continue
        row = {"peak": p, "trough": t, "groups": {}}
        for g in idx:
            s = idx[g].dropna()
            a = s[(s.index >= p - 18) & (s.index <= min(t, p + 6))]
            b = s[(s.index >= p) & (s.index <= t + 18)]
            if first[g] > p - 18 or not len(a):
                continue
            hi = a.idxmax()
            after = s[(s.index >= hi) & (s.index <= t + 18)]
            lo = after.idxmin()
            row["groups"][g] = {"high": hi, "high_vs_peak": (hi - p).n, "at_edge": hi in (a.index[0], a.index[-1]), "low": lo, "low_vs_trough": (lo - t).n, "fall": s[lo] / s[hi] - 1, "low_at_edge": lo == b.index[-1]}  # fmt: skip
        w = ph[(ph.index >= p - 18) & (ph.index <= t + 18)]
        z = sp[(sp.index >= p - 18) & (sp.index <= t + 18)]
        row["survey_low"] = {"month": w.idxmin(), "value": w.min(), "vs_trough": (w.idxmin() - t).n}  # fmt: skip
        row["credit_wide"] = {"month": z.idxmax(), "value": z.max(), "vs_trough": (z.idxmax() - t).n}  # fmt: skip
        out[str(p)] = row
    return out


def s6_periods(D) -> dict:
    g = between(D["groups"], "2001-01", "2025-09").copy()
    g.insert(0, "池子平均", D["pool"].reindex(g.index))
    exc = g.sub(D["cash"].reindex(g.index), axis=0)
    bad = g["池子平均"] <= g["池子平均"].quantile(0.10)
    out = {"n_bad": int(bad.sum()), "bad_pool_mean": g["池子平均"][bad].mean(), "rows": {}}  # fmt: skip
    for c in exc:
        k = 0.10 / (exc[c].std() * np.sqrt(12))
        x = exc[c] * k
        out["rows"][c] = {
            "vol": exc[c].std() * np.sqrt(12),
            "scale": k,
            "ann": x.mean() * 12,
            "sharpe": x.mean() / x.std() * np.sqrt(12),
            "dd": max_dd(x),
            "bad": x[bad].mean(),
            "median": x.median(),
            "n": len(x),
            "periods": {n: {"sharpe": between(x, a, b).mean() / between(x, a, b).std() * np.sqrt(12), "ann": between(x, a, b).mean() * 12, "n": len(between(x, a, b))} for n, (a, b) in PERIODS.items()},  # fmt: skip
        }
    us = D["ret"][GROUPS["美国大盘"]].loc["2001-01-01":].mean(axis=1)
    out["us_fall_month_end_vs_daily"] = {"month_end": max_dd(g["美国大盘"])["depth"], "daily": max_dd(us)["depth"]}  # fmt: skip
    yr = (1 + g).groupby(g.index.year).prod() - 1
    out["years"] = yr.drop(columns="池子平均").sub(yr["池子平均"], axis=0)
    out["pool_years"] = yr["池子平均"]
    return out


def s7_others(D) -> dict:
    m = D["m"]
    usd = np.log(month_end(fred("DTWEXBGS", "2006-01-01"))).diff()
    X = pd.DataFrame({"七到十年国债": m["IEF"], "黄金": m["GLD"], "油价基金": m["USO"], "美元": usd, "标普 500": m["SPY"]})  # fmt: skip
    g = D["groups"].copy()
    g.insert(0, "池子平均", D["pool"])
    d = pd.concat([g, X], axis=1).loc[pd.Period("2006-05", "M") : LAST].dropna()
    bad = d["标普 500"] <= d["标普 500"].quantile(0.10)
    calm = without_crises(d)
    out = {"n": len(d), "n_bad": int(bad.sum()), "all": {}, "bad": {}, "no_crisis": {}, "bad_mean": {}}  # fmt: skip
    for c in g:
        for k, x in (("all", d), ("bad", d[bad]), ("no_crisis", calm)):
            out[k][c] = {o: x[c].corr(x[o]) for o in X if not (c == "美国大盘" and o == "标普 500")}  # fmt: skip
        out["bad_mean"][c] = d[c][bad].mean()
    for o in X:
        out["bad_mean"][o] = d[o][bad].mean()
    return out


# ------------------------------------------------------------------------------------------------------------ six cards
def spells(sign: pd.Series) -> dict:
    s = sign[sign != 0]
    runs = (s != s.shift()).cumsum()
    n = s.groupby(runs).size()
    years = (s.index[-1] - s.index[0]).days / 365.25
    return {"on_plus": (s > 0).mean(), "switches_per_year": (len(n) - 1) / years, "median_spell": n.median(), "longest": n.max(), "days": len(s)}  # fmt: skip


def rank_reads(card: str) -> dict:
    s = scores(card)
    s = s[s.notna().sum(axis=1) >= 6]
    per = s.index.to_period("M")
    end = s.groupby(per).tail(1)
    end.index = end.index.to_period("M")
    pos = pd.Series(range(len(s)), index=s.index).groupby(per).cumcount()
    mid = s[(pos == 9).to_numpy()]
    mid.index = mid.index.to_period("M")
    rk = end.rank(axis=1, pct=True)
    top_share, bottom_share = ends(end)
    top = top_share == 1
    n = end.notna().sum(axis=1)
    keep, chance = [], []
    for a, b in zip(end.index[:-1], end.index[1:]):
        k = int(top.loc[a].sum())
        keep.append((top.loc[a] & top.loc[b]).sum() / k)
        chance.append(top.loc[b].sum() / n[b])
    corr1 = [end.loc[a].corr(end.loc[b], method="spearman") for a, b in zip(end.index[:-1], end.index[1:])]  # fmt: skip
    corr12 = [end.loc[a].corr(end.loc[b], method="spearman") for a, b in zip(end.index[:-12], end.index[12:])]  # fmt: skip
    # how much of the month-to-month picture is each fund's own average: ranks around the date's middle
    c = rk.sub(rk.mean(axis=1), axis=0)
    fixed = (c.mean() ** 2 * c.notna().sum()).sum() / (c**2).sum().sum()
    both = [end.loc[p].corr(mid.loc[p], method="spearman") for p in end.index.intersection(mid.index)]  # fmt: skip
    return {
        "first": end.index[0],
        "last": end.index[-1],
        "months": len(end),
        "by_calendar_month": rk[rk.index >= pd.Period("2015-01", "M")].groupby(lambda d: d.month).mean().T,  # fmt: skip
        "top_share": top_share.mean().sort_values(ascending=False),
        "top_share_mid": ends(mid)[0].mean(),
        "bottom_share": bottom_share.mean(),
        "kept_1m": np.mean(keep),
        "kept_chance": np.mean(chance),
        "rank_corr_1m": np.nanmean(corr1),
        "rank_corr_1m_negative": float(np.mean(np.array(corr1) < 0)),
        "rank_corr_12m": np.nanmean(corr12),
        "own_average_share": fixed,
        "month_end_vs_mid": np.nanmean(both),
        "by_year": rk.groupby(rk.index.year).mean().T,
        "spread": end.std(axis=1),
        "median_sd": end.std(axis=1).median(),
    }


def s8_signals(D) -> dict:
    out = {}
    s = scores("006")
    drift = -s["SPY"]
    feat = pd.read_parquet(saved("006", "stages/02_features/month_to_date_drift.parquet"))["drift"]  # fmt: skip
    end = drift.groupby(drift.index.to_period("M")).tail(1)
    end.index = end.index.to_period("M")
    end = end[end.index <= pd.Period("2025-02", "M")]
    out["006"] = {
        "first": s.index[0],
        "sessions_on": len(s),
        "share_on": len(s) / feat.loc[s.index[0] :].notna().sum(),
        "months": len(end),
        "month_end": stats(end),
        "abs": stats(end.abs()),
        "plus": (end > 0).mean(),
        "over_1pp": (end.abs() > 0.01).mean(),
        "over_2pp": (end.abs() > 0.02).sum(),
        "low": end.nsmallest(5),
        "high": end.nlargest(5),
        "series": end,
        "skew": end.skew(),
    }
    px = pd.read_parquet(saved("006", "stages/01_data/etf_bars.tr_index.parquet"))
    ex_m = end.idxmin()
    a = px[: (ex_m - 1).to_timestamp(how="end")].iloc[-1]
    b = px[: ex_m.to_timestamp(how="end")].iloc[-1]
    eq, bd = 60 * b["SPY"] / a["SPY"], 40 * b["IEF"] / a["IEF"]
    out["006"]["example"] = {"month": ex_m, "spy": b["SPY"] / a["SPY"] - 1, "ief": b["IEF"] / a["IEF"] - 1, "eq": eq, "bd": bd, "weight": eq / (eq + bd), "buy": 0.6 * (eq + bd) - eq}  # fmt: skip
    for card, col in (("051", "EFA"), ("054", "SPY")):
        x = scores(card)
        one = x.bfill(axis=1).iloc[:, 0]
        same = x.sub(one, axis=0).abs().max().max()
        end = one.groupby(one.index.to_period("M")).last()
        out[card] = {
            "first": one.index[0],
            "all_funds_equal": bool(same < 1e-12),
            "spells": spells(np.sign(one)),
            "sd": one.std(),
            "low": one.groupby(one.index.to_period("Q")).min().nsmallest(4),
            "high": one.groupby(one.index.to_period("Q")).max().nlargest(4),
            "month_end": end,
            "skew": one.skew(),
            "by_year_plus": (end > 0).groupby(end.index.year).mean(),
        }
    move = {k: out[k]["month_end"] for k in ("051", "054")}
    pair = pd.concat(move, axis=1).dropna()
    out["dollar_vs_oil"] = {"corr": pair.corr().iloc[0, 1], "same_sign": (np.sign(pair["051"]) == np.sign(pair["054"])).mean(), "n": len(pair)}  # fmt: skip
    for card in RANKED:
        out[card] = rank_reads(card)
    x = scores("055")
    om = pd.read_parquet(saved("055", "stages/02_features/oil_move.parquet"))["oil_move"]  # fmt: skip
    beta = x.div(om.where(om.abs() > 0.005), axis=0)
    be = beta.groupby(beta.index.to_period("M")).last()
    out["055"]["oil_move"] = om.groupby(om.index.to_period("M")).last().dropna()
    out["055"]["beta_mean"] = be.mean()
    out["055"]["beta_plus"] = (be > 0).where(be.notna()).astype(float).mean()
    out["055"]["beta_by_period"] = {k: between(be, a, b).mean() for k, (a, b) in PERIODS.items()}  # fmt: skip
    rb = be.rank(axis=1)
    out["055"]["beta_rank_corr_1m"] = np.nanmean([rb.iloc[i].corr(rb.iloc[i + 1]) for i in range(len(rb) - 1)])  # fmt: skip
    xe = x[x.notna().sum(axis=1) >= 6]
    xe = xe.groupby(xe.index.to_period("M")).last()
    side = np.sign(out["055"]["oil_move"]).reindex(xe.index)
    pairs = [(side[a] == side[b], xe.loc[a].corr(xe.loc[b], method="spearman")) for a, b in zip(xe.index[:-1], xe.index[1:])]  # fmt: skip
    out["055"]["rank_corr_same_oil"] = stats(pd.Series([c for k, c in pairs if k]))
    out["055"]["rank_corr_oil_turned"] = stats(pd.Series([c for k, c in pairs if not k]))  # fmt: skip
    out["055"]["oil_up"] = (om.dropna() > 0).mean()
    us = [c for c in CORE if c in ("SPY", "IWM", "QUAL", "USMV", "IWD", "IWN", "IWO")]
    r = x[x.notna().sum(axis=1) == 12]
    out["055"]["us_block_same_side"] = float((np.sign(r[["EEM", "INDA", "EWJ", "EFA", "VGK"]]).sum(axis=1).abs() == 5).mean())  # fmt: skip
    out["055"]["us_block"] = us
    return out


def s9_agree() -> dict:
    lean = {}
    for card in RUNS:
        s = scores(card)
        s = s.groupby(s.index.to_period("M")).last()
        s = s[s.index <= pd.Period("2025-02", "M")]
        if card in RANKED:
            s = s[s.notna().sum(axis=1) >= 6]
            s = s.sub(s.median(axis=1), axis=0)
        lean[card] = np.sign(s).replace(0, np.nan)
    out = {}
    cards = list(RUNS)
    for i, a in enumerate(cards):
        for b in cards[i + 1 :]:
            cols = [c for c in lean[a] if c in lean[b].columns]
            idx = lean[a].index.intersection(lean[b].index)
            if not cols or not len(idx):
                out[f"{a}-{b}"] = {"n": 0, "months": 0, "funds": []}
                continue
            x, y = lean[a].loc[idx, cols], lean[b].loc[idx, cols]
            ok = x.notna() & y.notna()
            same = (x == y) & ok
            by_month = (same.sum(axis=1) / ok.sum(axis=1))[ok.any(axis=1)]
            out[f"{a}-{b}"] = {"share": same.sum().sum() / ok.sum().sum(), "n": int(ok.sum().sum()), "months": len(by_month), "t": hac_mean_t(by_month - 0.5), "funds": cols}  # fmt: skip
    a = scores("055").groupby(lambda d: d.to_period("M")).last()
    b = scores("056").groupby(lambda d: d.to_period("M")).last()
    idx = a.index.intersection(b.index)
    rc = pd.Series({p: a.loc[p].corr(b.loc[p], method="spearman") for p in idx if (a.loc[p].notna() & b.loc[p].notna()).sum() >= 6})  # fmt: skip
    out["rank_corr_055_056"] = {"mean": rc.mean(), "median": rc.median(), "n": len(rc), "t": hac_mean_t(rc)}  # fmt: skip
    return out


def hac_mean_t(x: pd.Series, lags: int = 3) -> float:
    x = x.dropna().to_numpy()
    e = x - x.mean()
    v = e @ e / len(e)
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / len(e)
    return float(x.mean() / np.sqrt(v / len(e)))


def s10_recorded(D) -> dict:
    """What the recorded runs saved: the result file and the daily books, both at 10% volatility for the comparison."""
    cash = fred("DTB3") / 100 / 252
    out = {}
    for card in RUNS:
        ev = json.loads(saved(card, "signal_eval.json").read_text())
        p = ev["primary"]
        start = scores(card).index[0]
        if card == "056":
            s = scores(card)
            start = s[s.notna().sum(axis=1) >= 6].index[0]
        row = {
            "primary": {k: p[k] for k in p if isinstance(p[k], (int, float, str))},
            "sample": ev["sample"],
            "horizon": ev["primary_horizon"],
            "books": {},
        }
        books = {}
        for k in ("signal", "equal_weight"):
            b = book(card, k)["net"]  # fmt: skip
            books[k] = b[b.index >= start]
        c = cash.reindex(books["signal"].index.union(cash.index)).ffill()
        c = c.reindex(books["signal"].index)
        # above cash: a bought book pays the bill rate on the days it holds funds, a book half bought and half sold needs none
        gross = {k: book(card, k)["gross"].reindex(books[k].index) for k in books}  # fmt: skip
        idle = gross["equal_weight"] == 0
        x = {"equal_weight": books["equal_weight"] - c.where(~idle, 0.0)}
        if card in (
            "051",
            "054",
        ):  # all funds bought or all sold: the book pays or earns cash
            side = np.sign(gross["signal"] * gross["equal_weight"])
            x["signal"] = books["signal"] - c * side
        else:
            x["signal"] = books["signal"]
        m = {k: (1 + v).groupby(v.index.to_period("M")).prod() - 1 for k, v in x.items()}  # fmt: skip
        bad = m["equal_weight"] <= m["equal_weight"].quantile(0.10)
        for k, v in m.items():
            z = 0.10 / (v.std() * np.sqrt(12))
            row["books"][k] = {"scale": z, "ann": v.mean() * 12 * z, "sharpe": v.mean() / v.std() * np.sqrt(12), "dd": max_dd(v * z), "bad": (v * z)[bad].mean(), "n": len(v), "n_bad": int(bad.sum())}  # fmt: skip
        by_year = (1 + m["signal"]).groupby(m["signal"].index.year).prod() - 1
        row["signal_by_year"] = by_year
        crisis = (m["signal"].index >= pd.Period("2008-07", "M")) & (m["signal"].index <= pd.Period("2009-06", "M"))  # fmt: skip
        rest = m["signal"][~crisis]
        row["signal_without_2008_07_2009_06"] = {"sharpe": rest.mean() / rest.std() * np.sqrt(12), "n": len(rest)}  # fmt: skip
        out[card] = row
    return out


def coverage(D) -> dict:
    r = D["ret"][FUNDS]
    return {t: {"first": r[t].first_valid_index(), "last": r[t].last_valid_index(), "days": int(r[t].notna().sum()), "zero_days": float((r[t].dropna() == 0).mean())} for t in FUNDS}  # fmt: skip


def main() -> None:
    D = load()
    res = {
        "names": NAMES,
        "groups": GROUPS,
        "coverage": coverage(D),
        "s1": s1_alike(D),
        "s2": s2_spread(D),
        "s3": s3_shape(D),
        "s4": s4_macro(D),
        "s5": s5_turns(D),
        "s6": s6_periods(D),
        "s7": s7_others(D),
        "s8": s8_signals(D),
        "s9": s9_agree(),
        "s10": s10_recorded(D),
        "recessions": [(c["peak"], c["trough"]) for _, c in ex.nber_cycles().iterrows() if c["peak"] > pd.Period("1996-01", "M")],  # fmt: skip
    }
    OUT.write_text(json.dumps(clean(res), ensure_ascii=False, indent=None) + "\n")
    print("wrote", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
