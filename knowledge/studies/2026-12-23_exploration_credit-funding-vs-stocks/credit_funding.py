"""Credit spreads and funding readings against stocks: every number of the exploration page (G279, 2026-12-23).

``python knowledge/studies/2026-12-23_exploration_credit-funding-vs-stocks/credit_funding.py`` reads the lake (cut at
2025-09-30, stocks and Treasury-based series from 1993 on), computes the panels fixed in ``exploration_plan.md`` and
writes ``results/results.json`` and ``results/series.json``. Description only: dates of turns, same-day and same-month
relations, distributions. No return after an alarm or a signal is computed anywhere in this file.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_path
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as ex
from knowledge.shared.eda import explore_nb as nb

HERE = Path(__file__).resolve().parent
END = "2025-09-30"
START = "1993-01-01"
FUNDS = ["SPY", "IEF", "HYG", "LQD", "BKLN", "SHYG", "GLD", "GSG"]
YEAR = 252
RUNS = {
    "016": "data/signal_runs/reserve_drain_idea016/"
    "260533001efe6dbd63523c532a18535f401bf3eb09230d829c5100c6aaaf6ee9",
    "017": "data/signal_runs/credit_equity_wedge_idea017/"
    "6b4613fc07285a7efd87bd87480f2b3f8e07db98e2d7e82f332ef61209dfcdef",
}
#: same dates as the Treasury exploration of 2026-12-22
POLICY = [
    ("hike", "1994-02", "1995-02"),
    ("cut", "1995-07", "1996-01"),
    ("cut", "1998-09", "1998-11"),
    ("hike", "1999-06", "2000-05"),
    ("cut", "2001-01", "2003-06"),
    ("hike", "2004-06", "2006-06"),
    ("cut", "2007-09", "2008-12"),
    ("hike", "2015-12", "2018-12"),
    ("cut", "2019-07", "2020-03"),
    ("hike", "2022-03", "2023-07"),
    ("cut", "2024-09", "2025-09"),
]
CRISES = [("2008-09", "2009-06"), ("2020-02", "2020-06")]
PERIODS = [
    ("1993–2002", "1993-01", "2002-12"),
    ("2003–2012", "2003-01", "2012-12"),
    ("2013–2021", "2013-01", "2021-12"),
    ("2022–2025", "2022-01", "2025-09"),
]


# ----------------------------------------------------------------------------------------------- readers
def fred(series: str) -> pd.Series:
    """One series on the day it is about, 1993 to the cut-off."""
    return nb.fred(series, START, END)


def load() -> dict:
    panel = D.load_etf_panel(FUNDS, start="1993-01-01")
    ret = panel["ret"].loc[:END]
    cash = D.load_cash(ret.index).reindex(ret.index)
    codes = (
        "BAA10Y BAA AAA DRTSCILM WRESBAL TLAACBW027SBOG WALCL WTREGEN RRPONTSYD DFF DTB3 DGS10 DGS30 DFII10 "
        "CPIAUCSL DTWEXBGS INDPRO"
    ).split()
    f = {c: fred(c) for c in codes}
    return {"ret": ret, "cash": cash, "f": f}


# ----------------------------------------------------------------------------------------------- falls and alarms
def falls(ret: pd.Series, least: float = 0.20) -> pd.DataFrame:
    """Falls of the total return of SPY from its high, deepest first, ``least`` or deeper."""
    t = ex.drawdown_table(ret, n=15)
    return t[t["depth"] <= -least].sort_values("peak").reset_index(drop=True)


def runs(hit: pd.Series, gap: int) -> list:
    """Groups of True rows; more than ``gap`` rows without one starts a new group. Returns (first, last) positions."""
    pos = np.flatnonzero(hit.to_numpy())
    out = []
    for p in pos:
        if out and p - out[-1][1] <= gap:
            out[-1][1] = p
        else:
            out.append([p, p])
    return [tuple(x) for x in out]


def spread_alarms(s: pd.Series, rise: float) -> pd.DataFrame:
    s = s.dropna()
    low = s.rolling(YEAR, min_periods=YEAR).min()
    hit = (s - low) >= rise - 1e-9
    rows = []
    for a, b in runs(hit, YEAR):
        lo = s.iloc[max(a - YEAR + 1, 0) : a + 1].idxmin()
        hi = s.loc[s.index[a] : s.index[b]].idxmax()
        rows.append(
            {
                "alarm": s.index[a],
                "low_day": lo,
                "low": s[lo],
                "at_alarm": s.iloc[a],
                "high_day": hi,
                "high": s[hi],
                "last": s.index[b],
            }
        )
    return pd.DataFrame(rows)


def level_alarms(s: pd.Series, level: float, gap: int) -> pd.DataFrame:
    s = s.dropna()
    rows = []
    for a, b in runs(s >= level, gap):
        hi = s.iloc[a : b + 1].idxmax()
        rows.append(
            {
                "alarm": s.index[a],
                "low_day": s.index[a],
                "at_alarm": s.iloc[a],
                "high_day": hi,
                "high": s[hi],
                "last": s.index[b],
            }
        )
    return pd.DataFrame(rows)


def match(
    alarms: pd.DataFrame, fall: pd.DataFrame, dd: pd.Series, cycles, lag: int = 0
) -> list:
    """Each alarm beside the fall its episode overlaps. ``dd``: how far SPY stood below its high that day (known then)."""
    out = []
    for _, a in alarms.iterrows():
        known = a["alarm"] + pd.Timedelta(days=lag)
        hit = fall[(fall["peak"] <= a["high_day"]) & (fall["trough"] >= a["low_day"])]
        rec = cycles[
            (cycles["peak"].dt.start_time <= a["last"])
            & (cycles["trough"].dt.end_time >= a["low_day"])
        ]
        row = {
            k: (str(v.date()) if isinstance(v, pd.Timestamp) else float(v))
            for k, v in a.items()
        }
        row["known"] = str(known.date())
        row["stock_dd_known"] = float(dd.loc[:known].iloc[-1])
        row["stock_dd_alarm"] = float(dd.loc[: a["alarm"]].iloc[-1])
        row["recession"] = bool(len(rec))
        row["fall"] = None
        if len(hit):
            h = hit.iloc[0]
            row["fall"] = str(h["peak"].date())
            row["days_after_high"] = int((known - h["peak"]).days)
            row["days_after_low"] = int((known - h["trough"]).days)
        out.append(row)
    return out


# ----------------------------------------------------------------------------------------------- small statistics
def corr(a: pd.Series, b: pd.Series) -> float:
    d = pd.concat([a, b], axis=1).dropna()
    return float(d.iloc[:, 0].corr(d.iloc[:, 1]))


def without_crises(s):
    keep = pd.Series(True, index=s.index)
    for a, b in CRISES:
        keep[(s.index >= pd.Period(a, "M")) & (s.index <= pd.Period(b, "M"))] = False
    return s[keep]


def month_ret(r: pd.Series) -> pd.Series:
    x = r.dropna()
    return (1 + x).groupby(x.index.to_period("M")).prod() - 1


def stat(x: pd.Series, freq: str) -> dict:
    """Return above cash at 10% volatility a year: mean, Sharpe, largest drawdown (compounded)."""
    x = x.dropna()
    ann = ex.PERIODS_PER_YEAR[freq]
    k = 0.10 / (x.std() * math.sqrt(ann))
    w = (1 + x * k).cumprod()
    return {
        "n": int(len(x)),
        "vol_raw": float(x.std() * math.sqrt(ann)),
        "mean_raw": float(x.mean() * ann),
        "scale": float(k),
        "mean10": float(x.mean() * ann * k),
        "sharpe": float(x.mean() / x.std() * math.sqrt(ann)),
        "maxdd10": float((w / w.cummax().clip(lower=1) - 1).min()),
    }


def hist(x: pd.Series, lo: float, hi: float, step: float) -> dict:
    """Counts per bin and the count a normal curve of the same mean and width would give; ends are open."""
    x = x.dropna()
    e = np.arange(lo, hi + step / 2, step)
    c = np.histogram(x.clip(lo + 1e-9, hi - 1e-9), e)[0]
    m, s = x.mean(), x.std()
    cdf = np.array([0.5 * (1 + math.erf((v - m) / s / math.sqrt(2))) for v in e])
    cdf[0], cdf[-1] = 0.0, 1.0
    return {
        "mid": [round(float(v), 6) for v in (e[:-1] + e[1:]) / 2],
        "count": [int(v) for v in c],
        "normal": [round(float(v), 3) for v in np.diff(cdf) * len(x)],
    }


def reg(y, X, lags) -> dict:
    return ex.ols_nw(y, X, lags=lags)


def slim(r: dict, ann: int) -> dict:
    return {
        "n": r["n"],
        "alpha_year": r["coef"]["const"] * ann,
        "alpha_t": r["t"]["const"],
        "beta": {k: v for k, v in r["coef"].items() if k != "const"},
        "t": {k: v for k, v in r["t"].items() if k != "const"},
        "r2": r["r2"],
        "start": r["start"][:10],
        "end": r["end"][:10],
    }


# ----------------------------------------------------------------------------------------------- the panels
def panel_order(d: dict) -> dict:
    ret, f = d["ret"], d["f"]
    spy = ret["SPY"].dropna()
    w = (1 + spy).cumprod()
    dd = w / w.cummax() - 1
    cyc = ex.nber_cycles()
    cyc = cyc[cyc["peak"] >= pd.Period("1993-01", "M")]
    fall = falls(spy)
    near = falls(spy, 0.15)
    near = near[near["depth"] > -0.20]
    s = f["BAA10Y"]
    fund = (f["DFF"].reindex(f["DTB3"].index) - f["DTB3"]).dropna()
    fund20 = fund.rolling(20, min_periods=20).mean().dropna()
    loan = f["DRTSCILM"]
    alarms = {
        "spread": {
            f"{k:.2f}": match(spread_alarms(s, k), fall, dd, cyc)
            for k in (0.6, 0.8, 1.0)
        },
        "loan": {
            str(k): match(level_alarms(loan, k, 3), fall, dd, cyc, lag=55)
            for k in (10, 20, 30)
        },
        "fund": {
            f"{k:.2f}": match(level_alarms(fund20, k, YEAR), fall, dd, cyc)
            for k in (0.3, 0.5, 0.7)
        },
    }
    counts = []
    for who, by in alarms.items():
        for k, rows in by.items():
            hit = {r["fall"] for r in rows if r["fall"]}
            counts.append(
                {
                    "who": who,
                    "level": k,
                    "alarms": len(rows),
                    "with_fall": sum(r["fall"] is not None for r in rows),
                    "falls_hit": len(hit),
                    "falls": int(len(fall)),
                    "with_recession": sum(r["recession"] for r in rows),
                    "neither": sum(
                        r["fall"] is None and not r["recession"] for r in rows
                    ),
                }
            )
    rows = []
    for _, h in fall.iterrows():
        a, b = h["peak"], h["trough"]
        back = s.loc[a - pd.DateOffset(months=12) : b]  # the alarm rule's own window
        lo = back[back == back.min()].index[-1]
        hi = s.loc[a : b + pd.DateOffset(months=12)].idxmax()
        row = {
            "peak": str(a.date()),
            "trough": str(b.date()),
            "recovery": None if pd.isna(h["recovery"]) else str(h["recovery"].date()),
            "depth": float(h["depth"]),
            "spread_low_day": str(lo.date()),
            "spread_low": float(s[lo]),
            "spread_at_high": float(s.loc[:a].iloc[-1]),
            "low_minus_high_days": int((lo - a).days),
            "trough_minus_high_days": int((b - a).days),
            "spread_high_day": str(hi.date()),
            "spread_high": float(s[hi]),
            "spread_high_minus_trough_days": int((hi - b).days),
        }
        for who, k in (("spread", "0.80"), ("loan", "20"), ("fund", "0.50")):
            m = [r for r in alarms[who][k] if r["fall"] == row["peak"]]
            row[who] = m[0] if m else None
        q = loan.loc[: a + pd.Timedelta(days=1)]
        row["loan_at_high"] = float(q.iloc[-1])
        row["loan_at_high_quarter"] = str(q.index[-1].to_period("Q"))
        rows.append(row)
    year_dd = w / w.rolling(YEAR, min_periods=1).max() - 1
    for who in alarms.values():
        for rs in who.values():
            for r in rs:
                r["year_dd_known"] = float(year_dd.loc[: r["known"]].iloc[-1])
                miss = near[
                    (near["peak"] <= r["high_day"]) & (near["trough"] >= r["low_day"])
                ]
                r["near"] = str(miss.iloc[0]["peak"].date()) if len(miss) else None
    y11 = w.loc["2011-01-01":"2011-12-31"]  # below the 2007 high: no fall by the rule
    fall_2011 = float((y11 / y11.cummax() - 1).min())
    run = fund20.loc["1997-06-02":"2001-06-26"]
    on_share = float((run >= 0.5).mean())
    # NBER peaks: the last stock high, the spread low and the first alarms within 36 months before to the trough
    nber = []
    for _, c in cyc.iterrows():
        pk = c["peak"].end_time.normalize()
        a, b = pk - pd.DateOffset(months=24), c["trough"].end_time.normalize()
        ww = w.loc[a:b]
        row = {
            "peak": str(c["peak"]),
            "trough": str(c["trough"]),
            "announced": str(c["peak_announced"].date()),
            "stock_high": str(ww.idxmax().date()),
        }
        for who, k in (("spread", "0.80"), ("loan", "20"), ("fund", "0.50")):
            m = [
                r
                for r in alarms[who][k]
                if pd.Timestamp(r["last"]) >= pk and pd.Timestamp(r["alarm"]) <= b
            ]
            row[who] = m[0]["known"] if m else None
        for k in ("stock_high", "spread", "loan", "fund"):
            v = row[k]
            row[k + "_m"] = None if v is None else (pd.Period(v, "M") - c["peak"]).n
        nber.append(row)
    return {
        "falls": rows,
        "fall_2011": fall_2011,
        "near": [
            {
                "peak": str(r["peak"].date()),
                "trough": str(r["trough"].date()),
                "depth": float(r["depth"]),
            }
            for _, r in near.iterrows()
        ],
        "alarms": alarms,
        "counts": counts,
        "nber": nber,
        "fund_1997_on": on_share,
        "fund_max": {"day": str(fund20.idxmax().date()), "value": float(fund20.max())},
    }


def panel_share(d: dict) -> dict:
    ret, f = d["ret"], d["f"]
    spy = month_ret(ret["SPY"])
    ds = nb.monthly(f["BAA10Y"]).diff().rename("ds")
    dy = nb.monthly(f["DGS10"]).diff().rename("DGS10")
    base = pd.concat([ds, spy.rename("SPY"), dy], axis=1).dropna()
    out = {"periods": [], "lags": [], "dates": [], "freq": []}
    cases = [("全部", base)] + [
        (n, base.loc[pd.Period(a, "M") : pd.Period(b, "M")]) for n, a, b in PERIODS
    ]
    cases.append(("全部，去掉 2008 和 2020 年两次危机", without_crises(base)))
    crisis = base.drop(without_crises(base).index)
    cases.append(("只看两次危机", crisis))
    for n, x in cases:
        one = reg(x["ds"], x[["SPY"]], 3)
        two = reg(x["ds"], x[["SPY", "DGS10"]], 3)
        up, down = x[x["SPY"] >= 0], x[x["SPY"] < 0]
        out["periods"].append(
            {
                "name": n,
                "n": int(len(x)),
                "corr": corr(x["ds"], x["SPY"]),
                "beta": one["coef"]["SPY"],
                "t": one["t"]["SPY"],
                "r2": one["r2"],
                "r2_with_yield": two["r2"],
                "r2_down": corr(down["ds"], down["SPY"]) ** 2,
                "r2_up": corr(up["ds"], up["SPY"]) ** 2,
            }
        )
    calm = without_crises(base)
    # Moody's bonds have 20 years or more to run, the spread takes off a 10-year Treasury. The same spread against the
    # 30-year Treasury shows how much of the Treasury effect is that gap in length. The 30-year yield of 2002-02 to
    # 2006-02 is not an official one (data ledger, FRED-KI-3): the month changes that touch it are left out of both.
    s30 = (f["BAA10Y"] + f["DGS10"] - f["DGS30"]).dropna()
    x = base.assign(SPY1=base["SPY"].shift(1), ds30=nb.monthly(s30).diff()).dropna()
    gap = (x.index >= pd.Period("2002-02", "M")) & (
        x.index <= pd.Period("2006-02", "M")
    )
    y = x[~gap]
    steps = (
        ("同一个月的股票", ["SPY"]),
        ("再加上个月的股票", ["SPY", "SPY1"]),
        ("再加 10 年期国债收益率的变化", ["SPY", "SPY1", "DGS10"]),
    )
    out["steps"] = {
        "n_all": int(len(x)),
        "n": int(len(y)),
        "rows": [
            {
                "name": n,
                "all": reg(x["ds"], x[c], 3)["r2"],
                "ten": reg(y["ds"], y[c], 3)["r2"],
                "thirty": reg(y["ds30"], y[c], 3)["r2"],
            }
            for n, c in steps
        ],
    }
    for k in range(0, 7):
        prev = base["SPY"].shift(k)
        out["lags"].append(
            {
                "lag": k,
                "corr": corr(prev, base["ds"]),
                "corr_calm": corr(prev.reindex(calm.index), calm["ds"]),
            }
        )
    # the same regression with the month cut 5, 10 and 15 sessions before the month end
    px = (1 + ret["SPY"].dropna()).cumprod()
    daily = pd.concat(
        [f["BAA10Y"].rename("s"), px.rename("p")], axis=1, sort=True
    ).dropna()
    for back in (0, 5, 10, 15):
        x = daily.groupby(daily.index.to_period("M")).nth(-1 - back)
        c = corr(x["s"].diff(), x["p"].pct_change())
        out["dates"].append({"back": back, "corr": c, "r2": c**2})
    for n, k in (("一天", 1), ("一周（5 天）", 5), ("一个季度（63 天）", 63)):
        x = daily.iloc[::k]
        c = corr(x["s"].diff(), x["p"].pct_change())
        out["freq"].append({"name": n, "n": int(len(x) - 1), "corr": c, "r2": c**2})
    dec = base["SPY"].rank(pct=True)
    worst = base[dec <= 0.1]
    out["worst_months"] = {
        "n": int(len(worst)),
        "spy": float(worst["SPY"].mean()),
        "ds_mean": float(worst["ds"].mean()),
        "ds_median": float(worst["ds"].median()),
        "share_up": float((worst["ds"] > 0).mean()),
        "other_mean": float(base[dec > 0.1]["ds"].mean()),
    }
    big = base.sort_values("ds", ascending=False).head(10)
    out["big_months"] = [
        {"month": str(i), "ds": float(r["ds"]), "spy": float(r["SPY"])}
        for i, r in big.iterrows()
    ]
    out["scatter"] = {
        "m": [str(i) for i in base.index],
        "x": [round(float(v) * 100, 2) for v in base["SPY"]],
        "y": [round(float(v), 3) for v in base["ds"]],
    }
    # quarterly: survey change and reserve ratio change against the same quarter's stock return
    q = (1 + ret["SPY"].dropna()).groupby(
        ret["SPY"].dropna().index.to_period("Q")
    ).prod() - 1
    loan = f["DRTSCILM"].copy()
    loan.index = loan.index.to_period("Q")
    rows = []
    sq = (
        nb.monthly(f["BAA10Y"])
        .groupby(lambda p: p.asfreq("Q"))
        .last()
        .diff()
        .rename("spread")
    )
    for n, x in (("贷款调查", loan.diff()), ("信用利差", sq)):
        for k in range(0, 4):
            rows.append(
                {"who": n, "lag": k, "corr": corr(x, q.shift(k)), "n": int(len(x))}
            )
    out["quarter"] = rows
    hit = {p.asfreq("Q") for p in crisis.index}
    z = pd.concat([sq, q.rename("SPY")], axis=1).dropna()
    z = z[[p not in hit for p in z.index]]
    out["quarter_calm"] = {"n": int(len(z)), "r2": corr(z["spread"], z["SPY"]) ** 2}
    out["loan_spread_level"] = corr(
        loan, nb.monthly(f["BAA10Y"]).groupby(lambda p: p.asfreq("Q")).mean()
    )
    return out


def panel_hy(d: dict) -> dict:
    ret, cash, f = d["ret"], d["cash"], d["f"]
    x = ret.sub(cash, axis=0)
    out = {"daily": {}, "monthly": {}, "periods": [], "years": []}
    lag = pd.concat(
        [
            x["SPY"].rename("SPY"),
            x["SPY"].shift(1).rename("SPY1"),
            x["SPY"].shift(2).rename("SPY2"),
            x["IEF"].rename("IEF"),
        ],
        axis=1,
    )
    m = pd.DataFrame({c: month_ret(ret[c]) for c in FUNDS})
    mc = month_ret(cash)
    mx = m.sub(mc, axis=0)
    for c in ("HYG", "LQD", "BKLN", "SHYG"):
        y = x[c].dropna()
        # the first month of a fund is partial: monthly rows start with the first full month
        my = mx[c].loc[y.index[0].to_period("M") + 1 :]
        out["daily"][c] = {
            "same": slim(reg(y, lag[["SPY", "IEF"]], 5), YEAR),
            "lagged": slim(reg(y, lag, 5), YEAR),
        }
        out["monthly"][c] = {
            "all": slim(reg(my, mx[["SPY", "IEF"]], 3), 12),
            "calm": slim(reg(without_crises(my), mx[["SPY", "IEF"]], 3), 12),
        }
    # the four funds side by side: the months all of them have
    four = mx[["HYG", "SHYG", "BKLN", "LQD"]].loc[
        x["SHYG"].first_valid_index().to_period("M") + 1 :
    ]
    for c in four:
        out["monthly"][c]["common"] = slim(reg(four[c], mx[["SPY", "IEF"]], 3), 12)
    y = x["HYG"].dropna()
    my = mx["HYG"].loc[y.index[0].to_period("M") + 1 :]
    for n, a, b in [
        ("2007–2012", "2007-05", "2012-12"),
        ("2013–2021", "2013-01", "2021-12"),
        ("2022–2025", "2022-01", "2025-09"),
    ]:
        seg = my.loc[pd.Period(a, "M") : pd.Period(b, "M")]
        out["periods"].append({"name": n, **slim(reg(seg, mx[["SPY", "IEF"]], 3), 12)})
    fit = reg(my, mx[["SPY", "IEF"]], 3)
    left = (
        my - fit["coef"]["SPY"] * mx["SPY"] - fit["coef"]["IEF"] * mx["IEF"]
    ).dropna()
    mix = (fit["coef"]["SPY"] * mx["SPY"] + fit["coef"]["IEF"] * mx["IEF"]).reindex(
        my.index
    )
    common = pd.DataFrame(
        {"HYG": my, "mix": mix, "left": left, "SPY": mx["SPY"], "IEF": mx["IEF"]}
    ).dropna()
    worst = common["SPY"].rank(pct=True) <= 0.1
    book = {}
    for c in common:
        s = stat(common[c], "M")
        z = common[c] * s["scale"]
        s["worst_tenth_mean10"] = float(z[worst].mean())
        s["worst_tenth_median10"] = float(z[worst].median())
        s["skew"] = float(common[c].skew())
        book[c] = s
    out["book"] = book
    out["worst_n"] = int(worst.sum())
    out["book_periods"] = []
    for n, a, b in [
        ("2007–2012", "2007-05", "2012-12"),
        ("2013–2021", "2013-01", "2021-12"),
        ("2022–2025", "2022-01", "2025-09"),
    ]:
        for c in ("HYG", "mix", "SPY", "IEF"):
            z = common[c].loc[pd.Period(a, "M") : pd.Period(b, "M")]
            z = z * book[c]["scale"]
            ww = (1 + z).cumprod()
            wt = worst.reindex(z.index)
            out["book_periods"].append(
                {
                    "name": n,
                    "who": c,
                    "mean10": float(z.mean() * 12),
                    "sharpe": float(z.mean() / z.std() * math.sqrt(12)),
                    "maxdd10": float((ww / ww.cummax().clip(lower=1) - 1).min()),
                    "worst_n": int(wt.sum()),
                    "worst_mean10": float(z[wt].mean()),
                }
            )
    out["alpha_left_t_years"] = float(len(my) / 12)
    yr = common.groupby(common.index.year).sum()
    out["years"] = [
        {"year": int(i), "left": float(r["left"]), "HYG": float(r["HYG"])}
        for i, r in yr.iterrows()
    ]
    out["left_no2009"] = float(left[left.index.year != 2009].mean() * 12)
    out["left_worst"] = [
        {"month": str(i), "v": float(v)} for i, v in left.sort_values().head(5).items()
    ]
    out["left_best"] = [
        {"month": str(i), "v": float(v)}
        for i, v in left.sort_values(ascending=False).head(5).items()
    ]
    out["left_ds"] = {
        "corr": corr(left, nb.monthly(f["BAA10Y"]).diff()),
        "corr_left_calm": corr(without_crises(left), nb.monthly(f["BAA10Y"]).diff()),
    }
    out["vol_share"] = {
        "r2": fit["r2"],
        "share": fit["share"],
    }
    # one worked month
    k = pd.Period("2020-03", "M")
    out["example"] = {
        "month": str(k),
        "HYG": float(m["HYG"][k]),
        "SPY": float(m["SPY"][k]),
        "IEF": float(m["IEF"][k]),
        "cash": float(mc[k]),
        "mix": float(mix[k]),
        "left": float(left[k]),
        "spread_before": float(nb.monthly(f["BAA10Y"])[k - 1]),
        "spread_after": float(nb.monthly(f["BAA10Y"])[k]),
    }
    return out


def panel_dist(d: dict) -> dict:
    ret, f = d["ret"], d["f"]
    s = f["BAA10Y"]
    dd = s.diff().dropna()
    dm = nb.monthly(s).diff().dropna()
    out = {}
    for n, x in (("spread_day", dd), ("spread_month", dm)):
        t = ex.distribution_summary(x.rename(n)).loc[n]
        out[n] = {k: float(v) for k, v in t.items()}
        z = x.abs() / x.std()
        out[n]["beyond4"] = int((z > 4).sum())
    out["hist"] = hist(dm, -0.6, 0.6, 0.05)
    out["level"] = {
        "mean": float(s.mean()),
        "median": float(s.median()),
        "min": float(s.min()),
        "min_day": str(s.idxmin().date()),
        "max": float(s.max()),
        "max_day": str(s.idxmax().date()),
        "last": float(s.iloc[-1]),
        "last_day": str(s.index[-1].date()),
        "last_rank": float((s <= s.iloc[-1]).mean()),
    }
    spy = ret["SPY"]
    for n, x in (("widest_days", -dd), ("tightest_days", dd)):
        w = x.sort_values().head(6)
        out[n] = [
            {
                "day": str(i.date()),
                "ds": float(dd[i]),
                "spy": float(spy.get(i, np.nan)),
                "dy": float(f["DGS10"].diff()[i]),
            }
            for i in w.index
        ]
    loan = f["DRTSCILM"]
    out["loan"] = {
        "n": int(len(loan)),
        "median": float(loan.median()),
        "max": float(loan.max()),
        "max_q": str(loan.idxmax().to_period("Q")),
        "min": float(loan.min()),
        "min_q": str(loan.idxmin().to_period("Q")),
        "above20": float((loan >= 20).mean()),
        "last": float(loan.iloc[-1]),
        "last_q": str(loan.index[-1].to_period("Q")),
    }
    fund = (f["DFF"].reindex(f["DTB3"].index) - f["DTB3"]).dropna()
    big = fund.sort_values(ascending=False).head(5)
    out["fund"] = {
        "median": float(fund.median()),
        "mean": float(fund.mean()),
        "top": [{"day": str(i.date()), "v": float(v)} for i, v in big.items()],
    }
    return out


def panel_macro(d: dict) -> dict:
    f, ret = d["f"], d["ret"]
    s = nb.monthly(f["BAA10Y"])
    loan = f["DRTSCILM"].copy()
    loan.index = loan.index.to_period("Q")
    rr = (f["WRESBAL"] / f["TLAACBW027SBOG"].reindex(f["WRESBAL"].index)).dropna()
    rm = nb.monthly(rr) / 10  # $m over $bn, in percent
    cyc = ex.nber_cycles()
    rec = ex.recession_months(cyc, s.index)
    out = {
        "nber": {
            "spread_in": float(s[rec == 1].mean()),
            "spread_in_median": float(s[rec == 1].median()),
            "spread_out": float(s[rec == 0].mean()),
            "spread_out_median": float(s[rec == 0].median()),
            "n_in": int((rec == 1).sum()),
            "n_out": int((rec == 0).sum()),
        }
    }
    cpi = f["CPIAUCSL"]
    cpi.index = cpi.index.to_period("M")
    yoy = (cpi / cpi.shift(12) - 1) * 100
    rows = []
    x = pd.concat([s.rename("s"), yoy.rename("c")], axis=1).dropna()
    for n, a, b in (("低于 2%", -9, 2), ("2% 到 3%", 2, 3), ("高于 3%", 3, 99)):
        g = x[(x["c"] >= a) & (x["c"] < b)]["s"]
        rows.append(
            {
                "name": n,
                "n": int(len(g)),
                "mean": float(g.mean()),
                "median": float(g.median()),
            }
        )
    out["cpi"] = rows
    pol = []
    q = loan
    for kind, a, b in POLICY:
        pa, pb = pd.Period(a, "M"), pd.Period(b, "M")
        r = {
            "kind": kind,
            "start": a,
            "end": b,
            "spread_start": float(s[pa - 1]),
            "spread_end": float(s[pb]),
            "loan_start": float(q[pa.asfreq("Q")]),
            "loan_end": float(q[pb.asfreq("Q")]),
        }
        r["spread_chg"] = r["spread_end"] - r["spread_start"]
        if pa - 1 >= rm.index[0]:
            r["res_start"], r["res_end"] = float(rm[pa - 1]), float(rm[pb])
        pol.append(r)
    out["policy"] = pol
    # what moved in the same month: spread change against real yield, 10-year yield, dollar, gold, commodities
    ds = s.diff()
    mret = {c: month_ret(ret[c]) for c in ("SPY", "IEF", "GLD", "GSG", "HYG", "LQD")}
    others = {
        "SPY": mret["SPY"],
        "IEF": mret["IEF"].iloc[1:],
        "GLD": mret["GLD"].iloc[1:],
        "GSG": mret["GSG"].iloc[1:],
        "DTWEXBGS": nb.monthly(f["DTWEXBGS"]).pct_change(),
        "DFII10": nb.monthly(f["DFII10"]).diff(),
        "HYG": mret["HYG"].iloc[1:],
        "LQD": mret["LQD"].iloc[1:],
    }
    dres = rm.diff()
    rel = []
    for k, v in others.items():
        z = pd.concat([ds.rename("ds"), v.rename("v"), mret["SPY"].rename("m")], axis=1)
        z = z.dropna()
        w = z[z["m"].rank(pct=True) <= 0.1]
        rel.append(
            {
                "who": k,
                "n": int(len(z)),
                "start": str(z.index[0]),
                "corr_spread": corr(z["ds"], z["v"]),
                "corr_spread_calm": corr(
                    without_crises(z)["ds"], without_crises(z)["v"]
                ),
                "corr_spy": corr(z["m"], z["v"]),
                "spy_spread_same": corr(z["ds"], z["m"]),
                "spy_worst_same": float(w["m"].mean()),
                "worst_n": int(len(w)),
                "worst_mean": float(w["v"].mean()),
                "worst_median": float(w["v"].median()),
                "corr_reserve": corr(dres, v),
            }
        )
    out["relations"] = rel
    out["corr_reserve_spread"] = corr(dres, ds)
    # output: which month offset of 12-month output growth goes with the spread level most (no traded return here)
    ip = f["INDPRO"]
    ip.index = ip.index.to_period("M")
    g = (ip / ip.shift(12) - 1) * 100
    ll = ex.lead_lag_corr(s, g, range(-12, 13))
    b = ll.loc[ll["corr"].idxmin()]
    out["output"] = {
        "best_lag": int(b["lag"]),
        "corr": float(b["corr"]),
        "corr0": float(ll.loc[ll["lag"] == 0, "corr"].iloc[0]),
    }
    return out


def saved(run: str, name: str) -> pd.DataFrame:
    df = pd.read_parquet(shared_path(RUNS[run], "stages", name))
    return df


def as_series(df: pd.DataFrame) -> pd.Series:
    """A saved feature as one daily series, whatever its layout (wide by date, or long with a date column)."""
    if "date" in df.columns:
        df = df.set_index("date")
    df = df.select_dtypes("number")
    s = df.iloc[:, 0]
    s.index = pd.to_datetime(s.index)
    return s[~s.index.duplicated()].sort_index().loc[:END].dropna()


def spells(on: pd.Series) -> list:
    out = []
    for a, b in runs(on, 1):
        out.append((on.index[a], on.index[b], b - a + 1))
    return out


def panel_signals(d: dict) -> dict:
    f, ret = d["f"], d["ret"]
    spy = ret["SPY"].dropna()
    w = (1 + spy).cumprod()
    dd = w / w.cummax() - 1
    past = w / w.shift(YEAR) - 1
    out = {}
    ratio = as_series(saved("016", "02_features/reserve_ratio.parquet"))
    if ratio.max() < 1.5:
        ratio = ratio * 100
    chg = (ratio - ratio.shift(YEAR)).dropna()
    on = chg < 0
    z = pd.concat(
        [chg.rename("c"), past.rename("p"), dd.rename("dd")], axis=1, sort=True
    ).dropna()
    ms = z.groupby(z.index.to_period("M")).last()
    assets = f["WALCL"] / 1e6
    parts = {}
    # year ends: what the reserve ratio was made of
    comp = pd.DataFrame(
        {
            "res": f["WRESBAL"] / (1e6 if f["WRESBAL"].max() > 1e5 else 1e3),
            "fed": assets,
            "tga": f["WTREGEN"] / (1e6 if f["WTREGEN"].max() > 1e5 else 1e3),
        }
    )
    comp["rrp"] = (f["RRPONTSYD"] / 1e3).reindex(comp.index).ffill()
    comp = comp.dropna(subset=["res", "fed"])
    for day in ("2007-12-31", "2014-12-31", "2019-09-30", "2021-12-31", "2025-09-30"):
        r = comp.loc[:day].iloc[-1]
        # from the lake: the saved signal stops in 2025-03
        bank = f["TLAACBW027SBOG"].loc[: r.name].iloc[-1] / 1e3
        parts[day] = {k: float(v) for k, v in r.items()} | {
            "day": str(r.name.date()),
            "ratio": float(r["res"] / bank * 100),
        }
    out["016"] = {
        "start": str(chg.index[0].date()),
        "end": str(chg.index[-1].date()),
        "days": int(len(chg)),
        "share_drain": float(on.mean()),
        "spells_drain": [
            {"a": str(a.date()), "b": str(b.date()), "n": int(n)}
            for a, b, n in spells(on)
            if n >= 60
        ],
        "corr_past": corr(ms["c"], ms["p"]),
        "corr_past_no08": corr(
            ms[ms.index >= pd.Period("2010-01", "M")]["c"],
            ms[ms.index >= pd.Period("2010-01", "M")]["p"],
        ),
        "max": {"day": str(chg.idxmax().date()), "v": float(chg.max())},
        "min": {"day": str(chg.idxmin().date()), "v": float(chg.min())},
        "median": float(chg.median()),
        "parts": parts,
        "share_dd10_supply": float((z[z["dd"] <= -0.10]["c"] > 0).mean()),
        "days_dd10": int((z["dd"] <= -0.10).sum()),
        "share_other_supply": float((z[z["dd"] > -0.10]["c"] > 0).mean()),
    }
    ev = []
    for h in falls(spy).itertuples():
        if h.peak < chg.index[0]:
            continue
        ev.append(
            {
                "peak": str(h.peak.date()),
                "trough": str(h.trough.date()),
                "at_high": float(chg.loc[: h.peak].iloc[-1]),
                "at_low": float(chg.loc[: h.trough].iloc[-1]),
            }
        )
    out["016"]["at_falls"] = ev
    wedge = as_series(saved("017", "02_features/wedge.parquet"))
    cs = as_series(saved("017", "02_features/credit_spread.parquet"))
    val = as_series(saved("017", "02_features/equity_valuation.parquet"))
    pos = wedge > 0
    z = pd.concat(
        [wedge.rename("w"), past.rename("p"), dd.rename("dd")], axis=1, sort=True
    ).dropna()
    ms = z.groupby(z.index.to_period("M")).last()
    out["017"] = {
        "start": str(wedge.index[0].date()),
        "end": str(wedge.index[-1].date()),
        "days": int(len(wedge)),
        "share_pos": float(pos.mean()),
        "mean": float(wedge.mean()),
        "median": float(wedge.median()),
        "min": {"day": str(wedge.idxmin().date()), "v": float(wedge.min())},
        "max": {"day": str(wedge.idxmax().date()), "v": float(wedge.max())},
        "spells_pos": [
            {"a": str(a.date()), "b": str(b.date()), "n": int(n)}
            for a, b, n in spells(pos)
            if n >= 60
        ],
        "corr_past": corr(ms["w"], ms["p"]),
        "corr_spread": corr(
            wedge.groupby(wedge.index.to_period("M")).last(), nb.monthly(cs)
        ),
        "corr_val": corr(
            wedge.groupby(wedge.index.to_period("M")).last(), nb.monthly(val)
        ),
        "corr_two_legs": corr(nb.monthly(cs), nb.monthly(val)),
        "val_last": float(val.iloc[-1]),
        "year_share": {
            int(y): float(v) for y, v in pos.groupby(pos.index.year).mean().items()
        },
    }
    ev = []
    for h in falls(spy).itertuples():
        if h.peak < wedge.index[0]:
            continue
        ev.append(
            {
                "peak": str(h.peak.date()),
                "at_high": float(wedge.loc[: h.peak].iloc[-1]),
                "at_low": float(wedge.loc[: h.trough].iloc[-1]),
            }
        )
    out["017"]["at_falls"] = ev
    return out | {
        "_series": {"chg": chg, "wedge": wedge, "ratio": ratio, "cs": cs, "val": val}
    }


def series_file(d: dict, sig: dict) -> dict:
    """What the charts draw: weekly or monthly points, Moody's as spreads."""
    f, spy = d["f"], d["ret"]["SPY"].dropna()
    w = (1 + spy).cumprod()
    dd = (w / w.cummax() - 1) * 100

    def pack(s: pd.Series, rule: str, digits: int) -> dict:
        s = s.dropna()
        x = s.resample(rule).last().dropna()
        # a point carries the last day it holds, so no label runs past the cut-off
        days = s.index.to_series().resample(rule).last().dropna()
        return {
            "x": [str(i.date()) for i in days],
            "y": [round(float(v), digits) for v in x],
        }

    fund = (f["DFF"].reindex(f["DTB3"].index) - f["DTB3"]).dropna()
    loan = f["DRTSCILM"]
    qual = f["BAA"] - f["AAA"]
    return {
        "dd": pack(dd, "W-FRI", 2),
        "spread": pack(f["BAA10Y"], "W-FRI", 2),
        "quality": {
            "x": [str(i.date()) for i in qual.index],
            "y": [round(float(v), 2) for v in qual],
        },
        "loan": {
            "x": [str(i.date()) for i in loan.index],
            "y": [round(float(v), 1) for v in loan],
        },
        "fund": pack(fund.rolling(20).mean(), "W-FRI", 3),
        "ratio": pack(sig["ratio"], "W-FRI", 2),
        "chg": pack(sig["chg"], "W-FRI", 2),
        "wedge": pack(sig["wedge"], "W-FRI", 3),
    }


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not math.isfinite(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    return x


def main() -> None:
    d = load()
    sig = panel_signals(d)
    ser = sig.pop("_series")
    res = {
        "cutoff": END,
        "ranges": {
            **{
                c: [str(s.index[0].date()), str(s.index[-1].date()), int(len(s))]
                for c, s in d["f"].items()
            },
            **{
                c: [
                    str(d["ret"][c].dropna().index[0].date()),
                    str(d["ret"][c].dropna().index[-1].date()),
                    int(d["ret"][c].notna().sum()),
                ]
                for c in FUNDS
            },
        },
        "order": panel_order(d),
        "share": panel_share(d),
        "hy": panel_hy(d),
        "dist": panel_dist(d),
        "macro": panel_macro(d),
        "signals": sig,
    }
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    for n, v in (("results", res), ("series", series_file(d, ser))):
        (out / f"{n}.json").write_text(
            json.dumps(
                clean(v), ensure_ascii=False, indent=1 if n == "results" else None
            )
            + "\n"
        )
    print("saved", [p.name for p in sorted(out.glob("*.json"))])


if __name__ == "__main__":
    main()
