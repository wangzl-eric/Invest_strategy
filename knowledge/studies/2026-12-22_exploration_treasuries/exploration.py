"""US Treasuries exploration numbers (G252, 2026-12-22): products, drivers, tails, cycle, policy, supply, volatility.

Panels as listed in ``exploration_plan.md`` (committed before this file was run; the episode windows, policy dates and
rules of its last section were added to the plan before the run too). Description only: no panel sorts a tradable
asset's later return by a state known before it. Data stop at the exploratory cutoff 2025-09-30; no Treasury yield,
future or ETF of 1970-1992 is read (RES-001): every Treasury series starts 1993-01. The pysystemtrade futures are read
as Friday closes to 2010-05-31 only (the limit of their sign-off); no CME (Databento) data is read.

Run: PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_treasuries/exploration.py [section ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as ex
from knowledge.shared.eda.data import cutoff, load_etf_panel

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
START = pd.Timestamp(
    "1993-01-01"
)  # RES-001 holds every Treasury yield and future of 1970-1992
CPI_START = pd.Timestamp(
    "1992-01-01"
)  # CPI is not a Treasury series: one year earlier only to form the 1993 yoy
PST_END = pd.Timestamp("2010-05-31")  # the limit of the pysystemtrade sign-off
COVID = ("2020-02-20", "2020-04-30")
GFC = ("2007-06-01", "2010-12-31")


def dff_move_bp(dff: pd.Series, d0: str) -> float:
    """Second-source check of a hand-typed policy date: median of the effective rate over the 10 sessions after the date
    minus the median over the 10 sessions before it, in bp (a median, so a year-end or month-end spike does not count).
    The rule: the move has the sign of the policy change and is 15 bp or more; a date that fails is dropped and named.
    """
    t = pd.Timestamp(d0)
    before = dff[dff.index < t].tail(10)
    after = dff[dff.index >= t].head(10)
    return float((after.median() - before.median()) * 100)


ETFS = ["SHY", "IEI", "IEF", "TLT", "ZROZ", "BIL", "TIP", "AGG", "SPY"]
MATCH = {
    "SHY": "DGS2",
    "IEI": "DGS5",
    "IEF": "DGS10",
    "TLT": "DGS30",
    "ZROZ": "DGS30",
    "TIP": "DFII10",
}
LAST_MONTH = pd.Period("2025-09", "M")


# ---------------------------------------------------------------------------------------------------------- readers
def _lake() -> Path:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env().data_lake_root / "clean"


def fred(sid: str) -> pd.Series:
    d = pd.read_parquet(
        _lake() / "fred/macro/global/native" / f"series_id={sid}" / "part-000.parquet"
    )
    s = pd.Series(
        d["value"].to_numpy(), index=pd.DatetimeIndex(d["date"]), name=sid
    ).sort_index()
    first = CPI_START if sid in ("CPIAUCSL", "CPILFESL", "UNRATE") else START
    return s[(s.index >= first) & (s.index <= cutoff())].dropna()


def monthly_mean(s: pd.Series) -> pd.Series:
    m = s.groupby(s.index.to_period("M")).mean()
    return m[m.index <= LAST_MONTH]


def month_end(s: pd.Series) -> pd.Series:
    m = s.groupby(s.index.to_period("M")).last()
    return m[m.index <= LAST_MONTH]


_PANEL = None


def panel():
    global _PANEL
    if _PANEL is None:
        _PANEL = load_etf_panel(ETFS, start="1993-01-01")
    return _PANEL


def etf_monthly() -> pd.DataFrame:
    r = panel()["ret"]
    m = (1 + r).groupby(r.index.to_period("M")).prod(min_count=1) - 1
    m = m.where(r.notna().groupby(r.index.to_period("M")).any())
    return m[m.index <= LAST_MONTH]


def pst_weekly(inst: str) -> pd.DataFrame:
    """Friday closes of the back-adjusted price and the unadjusted contract price; 1993-01 to 2010-05 only."""
    root = _lake() / "pysystemtrade/futures_chain/pst/native"
    adj = pd.read_parquet(root / f"table=adjusted/instrument={inst}")
    mul = pd.read_parquet(root / f"table=multiple/instrument={inst}")
    adj = adj.groupby("session_date")["price"].last()
    mul = mul.groupby("session_date")["price"].last()
    df = pd.DataFrame({"adj": adj, "raw": mul})
    df.index = pd.DatetimeIndex(df.index)
    df = df[(df.index >= START) & (df.index <= PST_END)]
    wk = df.groupby(df.index.to_period("W-FRI")).last()
    wk.index = wk.index.end_time.normalize()
    return wk


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (pd.Timestamp, pd.Period)):
        return str(x.date()) if isinstance(x, pd.Timestamp) else str(x)
    if x is pd.NaT:
        return None
    return x


def _frame(df: pd.DataFrame) -> list:
    return _clean(df.reset_index().to_dict(orient="records"))


def save(name: str, obj: dict) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(_clean(obj), indent=1) + "\n")
    print("wrote", name)


def without(df, *windows):
    out = df
    for a, b in windows:
        out = out[(out.index < pd.Timestamp(a)) | (out.index > pd.Timestamp(b))]
    return out


# ---------------------------------------------------------------------------------------------------------- 1 products
def section1() -> None:
    p = panel()
    em = etf_monthly()
    y = {k: month_end(fred(k)) for k in set(MATCH.values())}
    rows = []
    for t, sid in MATCH.items():
        dy = y[sid].diff()
        d = pd.concat([em[t].rename("r"), dy.rename("dy")], axis=1).dropna()
        d = d[d.index >= pd.Period("2003-01", "M")] if t == "TIP" else d
        fit = ex.ols_nw(d["r"], d[["dy"]], 3)
        no_covid = d[
            (d.index.to_timestamp() < "2020-02-01")
            | (d.index.to_timestamp() > "2020-04-30")
        ]
        fit2 = ex.ols_nw(no_covid["r"], no_covid[["dy"]], 3)
        D = -fit["coef"]["dy"] * 100
        rows.append(
            {
                "etf": t,
                "yield": sid,
                "first_day": str(p["close"][t].dropna().index.min().date()),
                "n_months": fit["n"],
                "duration": D,
                "duration_ex_2020_02_04": -fit2["coef"]["dy"] * 100,
                "dv01_per_1000": D * 0.1,
                "r2": fit["r2"],
                "carry_per_year": fit["coef"]["const"] * 12,
            }
        )
    # ETF against the future of the same maturity, weekly, over the years both exist (2002-07 to 2010-05)
    r = p["ret"]
    wk_etf = (1 + r).groupby(r.index.to_period("W-FRI")).prod(min_count=1) - 1
    wk_etf.index = wk_etf.index.end_time.normalize()
    cash = fred("DTB3") / 100 / 52
    cashw = cash.groupby(cash.index.to_period("W-FRI")).last()
    cashw.index = cashw.index.end_time.normalize()
    track = []
    for etf, inst in (("SHY", "US2"), ("IEF", "US10"), ("TLT", "US20")):
        f = pst_weekly(inst)
        fr = f["adj"].diff() / f["raw"].shift(
            1
        )  # points of price on the contract price: a return on notional
        d = pd.concat(
            [wk_etf[etf].rename("etf"), fr.rename("fut"), cashw.rename("cash")], axis=1
        ).dropna()
        d = d[(d.index >= "2002-08-01") & (d.index <= PST_END)]
        fit = ex.ols_nw(d["etf"], d[["fut"]], 4)
        gap = d["etf"] - d["fut"] - d["cash"]
        track.append(
            {
                "etf": etf,
                "future": inst,
                "n_weeks": len(d),
                "corr": float(d["etf"].corr(d["fut"])),
                "beta_etf_on_fut": fit["coef"]["fut"],
                "gap_per_year": float(gap.mean() * 52),
                "gap_t": float(gap.mean() / (gap.std() / np.sqrt(len(gap)))),
                "start": str(d.index.min().date()),
                "end": str(d.index.max().date()),
            }
        )
    save("section1", {"duration": rows, "tracking": track})


# ---------------------------------------------------------------------------------------------------------- 2 drivers
def section2() -> None:
    ys = pd.concat(
        [fred(k).rename(k) for k in ("DGS2", "DGS5", "DGS10", "DGS30")], axis=1
    ).dropna()
    dy = ys.diff().dropna() * 100  # basis points
    periods = {
        "1993-2025": ("1993-01-01", "2025-09-30"),
        "1993-1999": ("1993-01-01", "1999-12-31"),
        "2000-2009": ("2000-01-01", "2009-12-31"),
        "2010-2019": ("2010-01-01", "2019-12-31"),
        "2020-2025": ("2020-01-01", "2025-09-30"),
    }

    def pca(x: pd.DataFrame) -> dict:
        c = np.cov(x.to_numpy().T)
        w, v = np.linalg.eigh(c)
        order = np.argsort(w)[::-1]
        w, v = w[order], v[:, order]
        v = v * np.sign(v[:, [0]].sum(axis=0))  # level loads positive
        v[:, 1] = v[:, 1] * (
            1 if v[-1, 1] > v[0, 1] else -1
        )  # slope: long end positive
        return {
            "share": (w / w.sum()).tolist(),
            "loadings": {
                f"pc{i + 1}": dict(zip(x.columns, v[:, i].round(3))) for i in range(3)
            },
            "n": len(x),
        }

    daily = {k: pca(dy[a:b]) for k, (a, b) in periods.items()}
    daily["1993-2025 without 2020-02-20..04-30"] = pca(without(dy, COVID))
    monthly = ys.groupby(ys.index.to_period("M")).last().diff().dropna() * 100
    mon = {
        k: pca(
            monthly[
                (monthly.index >= pd.Period(a[:7], "M"))
                & (monthly.index <= pd.Period(b[:7], "M"))
            ]
        )
        for k, (a, b) in periods.items()
    }
    # level / slope / curvature of the yield changes, and how much of an ETF's monthly return each explains
    L = (ys["DGS2"] + ys["DGS5"] + ys["DGS10"] + ys["DGS30"]) / 4
    S = ys["DGS10"] - ys["DGS2"]
    C = 2 * ys["DGS5"] - ys["DGS2"] - ys["DGS10"]
    fac = pd.concat(
        [L.rename("level"), S.rename("slope"), C.rename("curvature")], axis=1
    )
    fm = fac.groupby(fac.index.to_period("M")).last().diff() * 100
    em = etf_monthly()
    reg = {}
    for t in ("SHY", "IEF", "TLT"):
        for name, (a, b) in {
            "2003-2025": ("2003-01", "2025-09"),
            "2003-2012": ("2003-01", "2012-12"),
            "2013-2025": ("2013-01", "2025-09"),
        }.items():
            fit = ex.ols_nw(em[t][a:b], fm[a:b], 3)
            reg[f"{t} {name}"] = {k: fit[k] for k in ("n", "r2", "coef", "t", "share")}
    save("section2", {"pca_daily": daily, "pca_monthly": mon, "regressions": reg})


# -------------------------------------------------------------------------------------------------------- 3 distribution
def section3() -> None:
    p = panel()
    r = p["ret"][["SHY", "IEI", "IEF", "TLT", "ZROZ", "SPY"]]
    em = etf_monthly()[["SHY", "IEI", "IEF", "TLT", "ZROZ", "SPY"]]
    out = {
        "daily": _frame(ex.distribution_summary(r)),
        "monthly": _frame(ex.distribution_summary(em)),
    }
    out["tails_daily"] = {
        "all": _frame(ex.tail_table(r, (0.01, 0.05), "D")),
        "ex_2020_02_04": _frame(ex.tail_table(without(r, COVID), (0.01, 0.05), "D")),
        "ex_2007_2010": _frame(ex.tail_table(without(r, GFC), (0.01, 0.05), "D")),
    }
    emt = em.copy()
    emt.index = emt.index.to_timestamp()
    out["tails_monthly_5pct"] = {
        "all": _frame(ex.tail_table(emt, (0.05,), "M")),
        "ex_2020_02_04": _frame(
            ex.tail_table(without(emt, ("2020-02-01", "2020-04-30")), (0.05,), "M")
        ),
        "ex_2007_2010": _frame(ex.tail_table(without(emt, GFC), (0.05,), "M")),
    }
    out["n_obs"] = {
        "daily_min": int(r.notna().sum().min()),
        "monthly_min": int(em.notna().sum().min()),
    }
    out["worst_days"] = {
        t: _frame(ex.worst_periods(r[t].dropna(), 10)) for t in ("IEF", "TLT", "SHY")
    }
    out["worst_months"] = {
        t: _frame(ex.worst_periods(emt[t].dropna(), 10)) for t in ("IEF", "TLT", "SHY")
    }
    out["acf"] = _frame(ex.acf_table(r, (1, 2, 3, 4, 5)))
    out["acf_sq"] = _frame(ex.acf_table(r, (1, 2, 3, 4, 5), squared=True))
    out["acf_sq_ex_2020"] = _frame(
        ex.acf_table(without(r, COVID), (1, 2, 3, 4, 5), squared=True)
    )
    out["drawdowns"] = {
        t: _frame(ex.drawdown_table(r[t].dropna(), 5)) for t in ("IEF", "TLT", "SPY")
    }
    # leverage test: does a bad day raise the volatility that follows? bad = return in the worst 5% of its own history
    lev = {}
    for t in ("SPY", "IEF", "TLT"):
        x = r[t].dropna()
        fwd = x[::-1].rolling(21).std()[::-1].shift(-1) * np.sqrt(
            252
        )  # sd of the next 21 sessions
        thr = x.quantile(0.05)
        bad = x <= thr
        good = x >= x.quantile(0.95)
        for label, mask in (
            ("all", pd.Series(True, index=x.index)),
            ("ex_2020_02_04", ~((x.index >= COVID[0]) & (x.index <= COVID[1]))),
        ):
            m = pd.Series(mask, index=x.index)
            ok = fwd.notna() & m
            lev[f"{t} {label}"] = {
                "n_bad": int((bad & ok).sum()),
                "fwd_vol_after_bad": float(fwd[bad & ok].mean()),
                "fwd_vol_after_all": float(fwd[ok].mean()),
                "ratio": float(fwd[bad & ok].mean() / fwd[ok].mean()),
                "fwd_vol_after_good": float(fwd[good & ok].mean()),
                "ratio_good": float(fwd[good & ok].mean() / fwd[ok].mean()),
            }
    out["leverage"] = lev
    save("section3", out)


# ------------------------------------------------------------------------------------------------------------ 4 cycle
def spells(spread: pd.Series, min_len: int = 3) -> list:
    """Runs of at least ``min_len`` months below zero, with the first month at or above zero after each."""
    neg = (spread < 0).to_numpy()
    idx = spread.index
    out, i = [], 0
    while i < len(neg):
        if neg[i]:
            j = i
            while j < len(neg) and neg[j]:
                j += 1
            if j - i >= min_len:
                out.append(
                    {
                        "start": idx[i],
                        "end": idx[j - 1],
                        "months": j - i,
                        "resteepen": idx[j] if j < len(idx) else None,
                        "depth": float(spread.iloc[i:j].min()),
                    }
                )
            i = j
        else:
            i += 1
    return out


def section4() -> None:
    y2, y10 = month_end(fred("DGS2")), month_end(fred("DGS10"))
    d10, b3 = monthly_mean(fred("DGS10")), monthly_mean(fred("DTB3"))
    d2 = monthly_mean(fred("DGS2"))
    s2s10 = (d10 - d2).dropna()
    s3m10 = (d10 - b3).dropna()
    cyc = ex.nber_cycles()
    cyc = cyc[cyc["peak"] >= pd.Period("1993-01", "M")]
    dff = fred("DFF")
    first_cut = {"2001": "2001-01-03", "2007": "2007-09-18", "2020": "2019-07-31"}
    # second source for the hand-typed first-cut dates: DFF must fall by 20 bp or more within 5 days of the date
    check = {}
    for k, d in first_cut.items():
        mv = dff_move_bp(dff, d)
        check[k] = {"date": d, "dff_change_bp": mv, "ok": bool(mv <= -15)}
    res = {"check": check, "spells": {}, "recessions": []}
    for name, s in (("2s10s", s2s10), ("10y-3m", s3m10)):
        rows = []
        for sp in spells(s):
            nxt = [
                r
                for _, r in cyc.iterrows()
                if r["peak"] >= sp["start"] and (r["peak"] - sp["start"]).n <= 36
            ]
            rows.append(
                {
                    "start": str(sp["start"]),
                    "end": str(sp["end"]),
                    "months": sp["months"],
                    "deepest": sp["depth"],
                    "resteepen": str(sp["resteepen"])
                    if sp["resteepen"] is not None
                    else None,
                    "nber_peak": str(nxt[0]["peak"]) if nxt else None,
                    "months_start_to_peak": (nxt[0]["peak"] - sp["start"]).n
                    if nxt
                    else None,
                    "months_resteepen_to_peak": (nxt[0]["peak"] - sp["resteepen"]).n
                    if nxt and sp["resteepen"] is not None
                    else None,
                }
            )
        res["spells"][name] = rows
    for _, r in cyc.iterrows():
        k = str(r["peak"].year)
        res["recessions"].append(
            {
                "peak": str(r["peak"]),
                "trough": str(r["trough"]),
                "peak_announced": r["peak_announced"],
                "first_cut": first_cut.get(k),
                "months_first_cut_to_peak": (r["peak"] - pd.Period(first_cut[k], "M")).n
                if k in first_cut
                else None,
                "yield_10y_at_peak": float(y10.get(r["peak"], np.nan)),
                "yield_2y_at_peak": float(y2.get(r["peak"], np.nan)),
            }
        )
    res["series"] = {
        "2s10s": [[str(i), float(v)] for i, v in s2s10.items()],
        "10y-3m": [[str(i), float(v)] for i, v in s3m10.items()],
    }
    res["recession_months"] = [
        [str(r["peak"]), str(r["trough"])] for _, r in cyc.iterrows()
    ]
    save("section4", res)


# ------------------------------------------------------------------------------------------------- 5 inflation and policy
POLICY = {
    "hike 1994-95": ("1994-02-04", "1995-02-01"),
    "cut 1995-96": (
        "1995-07-06",
        "1996-01-31",
    ),  # the 1997-03-25 hike lies between this cut cycle and the next
    "cut 1998": ("1998-09-29", "1998-11-17"),
    "hike 1999-00": ("1999-06-30", "2000-05-16"),
    "cut 2001-03": ("2001-01-03", "2003-06-25"),
    "hike 2004-06": ("2004-06-30", "2006-06-29"),
    "cut 2007-08": ("2007-09-18", "2008-12-16"),
    "hike 2015-18": ("2015-12-16", "2018-12-19"),
    "cut 2019-20": ("2019-07-31", "2020-03-15"),
    "hike 2022-23": ("2022-03-16", "2023-07-26"),
    "cut 2024-": ("2024-09-18", None),
}


def section5() -> None:
    cpi = fred("CPIAUCSL")
    cpi_m = cpi.groupby(cpi.index.to_period("M")).last()
    yoy = (cpi_m / cpi_m.shift(12) - 1) * 100
    yoy = yoy[yoy.index >= pd.Period("1993-01", "M")]
    y10 = month_end(fred("DGS10"))
    spy = etf_monthly()["SPY"]
    dy10 = y10.diff()
    em = etf_monthly()
    out = {}
    # yields against CPI
    d = pd.concat(
        [monthly_mean(fred("DGS10")).rename("y10"), yoy.rename("cpi")], axis=1
    ).dropna()
    out["y10_vs_cpi"] = {
        k: {
            "corr": float(d.loc[a:b, "y10"].corr(d.loc[a:b, "cpi"])),
            "n": int(len(d.loc[a:b])),
        }
        for k, (a, b) in {
            "1993-2025": ("1993-01", "2025-09"),
            "1993-1999": ("1993-01", "1999-12"),
            "2000-2009": ("2000-01", "2009-12"),
            "2010-2019": ("2010-01", "2019-12"),
            "2020-2025": ("2020-01", "2025-09"),
        }.items()
    }
    # stock-bond correlation by CPI bucket: SPY return against the fall in the 10-year yield in the same month, and
    # SPY against TLT from 2003 (monthly); with and without the 2020 and 2007-2010 windows
    bucket = pd.cut(yoy, [-10, 2, 3, 20], labels=["below 2%", "2 to 3%", "above 3%"])
    rows = {}
    for name, (x, lab) in {
        "SPY vs minus change of 10y yield (1993+)": (-dy10, "y"),
        "SPY vs TLT (2003+)": (em["TLT"], "t"),
    }.items():
        d = pd.concat(
            [
                spy.rename("spy"),
                x.rename("bond"),
                bucket.rename("b"),
                yoy.rename("yoy"),
            ],
            axis=1,
        ).dropna()
        for scope, mask in {
            "all": pd.Series(True, index=d.index),
            "ex_2020_02_04": ~(
                (d.index >= pd.Period("2020-02", "M"))
                & (d.index <= pd.Period("2020-04", "M"))
            ),
            "ex_2007_2010": ~(
                (d.index >= pd.Period("2007-06", "M"))
                & (d.index <= pd.Period("2010-12", "M"))
            ),
        }.items():
            dd = d[mask]
            rows[f"{name} | {scope}"] = {
                str(b): {
                    "corr": float(g["spy"].corr(g["bond"])) if len(g) > 5 else None,
                    "n": int(len(g)),
                }
                for b, g in dd.groupby("b", observed=True)
            } | {"all": {"corr": float(dd["spy"].corr(dd["bond"])), "n": int(len(dd))}}
    out["stock_bond"] = rows
    r36 = spy.rolling(36).corr(-dy10)
    out["rolling36"] = [[str(i), float(v)] for i, v in r36.dropna().items()]
    out["cpi_yoy"] = [[str(i), float(v)] for i, v in yoy.items()]
    # policy cycles: second-source check of the typed dates, then yield change and ETF return around first and last move
    dff = fred("DFF")
    ys = {k: fred(k) for k in ("DGS2", "DGS10", "DGS30")}
    pr = panel()["ret"]
    res = []
    for name, (a, b) in POLICY.items():
        row = {"cycle": name, "first": a, "last": b}
        for tag, d0 in (("first", a), ("last", b)):
            if d0 is None:
                row[f"{tag}_dff_bp"] = None
                continue
            row[f"{tag}_dff_bp"] = dff_move_bp(dff, d0)
        sign = 1 if name.startswith("hike") else -1
        ok = {
            t: row[f"{t}_dff_bp"] is not None and sign * row[f"{t}_dff_bp"] >= 15 - 1e-9
            for t in ("first", "last")
        }
        row["date_ok"] = ok
        row["dates_ok"] = all(ok[t] for t in ok if row[f"{t}_dff_bp"] is not None)
        t0 = pd.Timestamp(a)
        t1 = pd.Timestamp(b) if b else None
        wins = {
            "before (6m to first move)": (t0 - pd.DateOffset(months=6), t0),
            "during (first to last move)": (t0, t1)
            if t1 is not None
            else (t0, pd.Timestamp("2025-09-30")),
            "after (last move + 6m)": (t1, t1 + pd.DateOffset(months=6))
            if t1 is not None
            else (None, None),
        }
        need = {
            "before (6m to first move)": ("first",),
            "during (first to last move)": ("first", "last") if b else ("first",),
            "after (last move + 6m)": ("last",),
        }
        for wn, (s, e) in wins.items():
            if s is None or not all(
                ok[t] for t in need[wn]
            ):  # a window that rests on a failed date is dropped
                continue
            e = min(e, pd.Timestamp("2025-09-30"))
            cell = {}
            for k, v in ys.items():
                v0 = v[:s].iloc[-1] if len(v[:s]) else np.nan
                v1 = v[:e].iloc[-1] if len(v[:e]) else np.nan
                cell[f"{k}_bp"] = float((v1 - v0) * 100)
            for t in ("SHY", "IEF", "TLT"):
                x = pr[t][(pr.index > s) & (pr.index <= e)].dropna()
                cell[f"{t}_ret"] = (
                    float((1 + x).prod() - 1)
                    if len(x) > 20 and pr[t].first_valid_index() <= s
                    else None
                )
            row[wn] = cell
        res.append(row)
    out["policy"] = res
    save("section5", out)


# ------------------------------------------------------------------------------------------------- 6 supply and holders
EPISODES = {
    "2020-03 dash for cash": ("2020-03-02", "2020-03-31"),
    "2022 inflation sell-off": ("2022-01-03", "2022-12-30"),
    "2023-08..10 term premium": ("2023-07-31", "2023-10-31"),
    "2025-04 tariffs": ("2025-04-01", "2025-04-30"),
}
COT = {
    "2y": "042601",
    "5y": "044601",
    "10y": "043602",
    "ultra10": "043607",
    "bond": "020601",
    "ultra_bond": "020604",
}
#: face value of one contract in dollars (CME contract specifications: 2-year note $200,000, the others $100,000)
FACE = {
    "042601": 200_000,
    "044601": 100_000,
    "043602": 100_000,
    "043607": 100_000,
    "020601": 100_000,
    "020604": 100_000,
}


def section6() -> None:
    root = _lake() / "official"
    out = {}
    notes = []
    for st in ("Note", "Bond"):
        a = pd.read_parquet(root / f"auctions/us_treasury/native/security_type={st}")
        a = a[
            ~a["tips"].fillna(False).astype(bool) & ~a["frn"].fillna(False).astype(bool)
        ]
        notes.append(a)
    a = pd.concat(notes)
    a["date"] = pd.to_datetime(a["date"])
    a = a[(a["date"] >= "1993-01-01") & (a["date"] <= cutoff())]
    a["year"] = a["date"].dt.year
    g = a.groupby("year")
    yr = pd.DataFrame(
        {
            "auctions": g.size(),
            "offered_bn": g["offering_amt"].sum() / 1e9,
            "bid_to_cover": g["bid_to_cover_ratio"].mean(),
            "indirect_share": g.apply(
                lambda x: x["indirect_bidder_accepted"].sum()
                / x["total_accepted"].where(x["indirect_bidder_accepted"].notna()).sum()
                if x["indirect_bidder_accepted"].notna().any()
                else np.nan
            ),
            "dealer_share": g.apply(
                lambda x: x["primary_dealer_accepted"].sum()
                / x["total_accepted"].where(x["primary_dealer_accepted"].notna()).sum()
                if x["primary_dealer_accepted"].notna().any()
                else np.nan
            ),
        }
    )
    out["auctions_by_year"] = _frame(yr)
    # SOMA: Fed holdings of Treasuries, year ends
    s = pd.read_parquet(root / "holdings/soma_treasury/native/table=summary")
    s["date"] = pd.to_datetime(s["date"])
    s = s[s["date"] <= cutoff()].set_index("date").sort_index()
    s["treasuries"] = (
        s["bills"] + s["notes_bonds"] + s["tips"].fillna(0) + s["frns"].fillna(0)
    )
    ye = s["treasuries"].groupby(s.index.year).last() / 1e9
    out["soma_year_end_bn"] = [[int(k), float(v)] for k, v in ye.items()]
    out["soma_peak"] = {
        "date": str(s["treasuries"].idxmax().date()),
        "bn": float(s["treasuries"].max() / 1e9),
    }
    out["soma_series"] = [
        [str(i.date()), float(v / 1e9)] for i, v in s["treasuries"].iloc[::4].items()
    ]
    # CFTC: asset managers and leveraged funds in the Treasury futures, weekly (TFF report, 2006-06 on)
    c = pd.read_parquet(root / "positions/cftc_cot/native/table=financial")
    c["report_date"] = pd.to_datetime(c["report_date"])
    c = c[
        c["cftc_contract_market_code"].isin(COT.values())
        & (c["report_date"] <= cutoff())
    ]
    face = (
        c["cftc_contract_market_code"].map(FACE) / 1e9
    )  # $bn of face value per contract
    c["net_am"] = (
        c["asset_mgr_positions_long_all"] - c["asset_mgr_positions_short_all"]
    ) * face
    c["net_lm"] = (
        c["lev_money_positions_long_all"] - c["lev_money_positions_short_all"]
    ) * face
    wk = c.groupby(["report_date"]).agg(
        am=("net_am", "sum"), lm=("net_lm", "sum"), oi=("open_interest_all", "sum")
    )  # am, lm in $bn of face value
    wk = wk[wk.index >= "2006-06-13"]
    out["cot_weekly"] = [
        [str(i.date()), float(r.am), float(r.lm), float(r.oi)]
        for i, r in wk.iloc[::2].iterrows()
    ]
    out["cot_corr"] = {
        "levels": {
            "all": float(wk["am"].corr(wk["lm"])),
            "ex_2020_02_04": float(
                without(wk, COVID)["am"].corr(without(wk, COVID)["lm"])
            ),
            "ex_2007_2010": float(without(wk, GFC)["am"].corr(without(wk, GFC)["lm"])),
        },
        "weekly_changes": {"all": float(wk["am"].diff().corr(wk["lm"].diff()))},
        "lm_net_short_peak_bn": {
            "date": str(wk["lm"].idxmin().date()),
            "value": float(wk["lm"].min()),
        },
        "am_net_long_peak_bn": {
            "date": str(wk["am"].idxmax().date()),
            "value": float(wk["am"].max()),
        },
        "latest": {
            "date": str(wk.index.max().date()),
            "am": float(wk["am"].iloc[-1]),
            "lm": float(wk["lm"].iloc[-1]),
        },
    }
    by = {}
    for k, code in COT.items():
        d = (
            c[c["cftc_contract_market_code"] == code]
            .set_index("report_date")
            .sort_index()
        )
        by[k] = {
            "first": str(d.index.min().date()),
            "am_latest": float(d["net_am"].iloc[-1]),
            "lm_latest": float(d["net_lm"].iloc[-1]),
        }
    out["cot_by_contract"] = by
    # single episodes
    pr = panel()["ret"]
    ys = {k: fred(k) for k in ("DGS2", "DGS10", "DGS30", "VIXCLS")}
    eps = []
    for name, (s0, e0) in EPISODES.items():
        s0, e0 = pd.Timestamp(s0), pd.Timestamp(e0)
        row = {"episode": name, "from": str(s0.date()), "to": str(e0.date())}
        for k in ("DGS2", "DGS10", "DGS30"):
            v = ys[k]
            row[f"{k}_bp"] = float(
                (v[:e0].iloc[-1] - v[: s0 - pd.Timedelta(days=1)].iloc[-1]) * 100
            )
        v = ys["DGS10"][s0:e0]
        row["dgs10_range"] = [float(v.min()), float(v.max())]
        row["largest_daily_10y_move_bp"] = float(
            (ys["DGS10"].diff() * 100)[s0:e0].abs().max()
        )
        for t in ("SHY", "IEF", "TLT", "SPY"):
            x = pr[t][s0:e0].dropna()
            row[f"{t}_ret"] = float((1 + x).prod() - 1)
        w = wk[(wk.index >= s0 - pd.Timedelta(days=7)) & (wk.index <= e0)]
        row["am_change_bn"] = (
            float(w["am"].iloc[-1] - w["am"].iloc[0]) if len(w) > 1 else None
        )
        row["lm_change_bn"] = (
            float(w["lm"].iloc[-1] - w["lm"].iloc[0]) if len(w) > 1 else None
        )
        sub = a[(a["date"] >= s0) & (a["date"] <= e0)]
        row["auctions"] = int(len(sub))
        row["bid_to_cover_mean"] = (
            float(sub["bid_to_cover_ratio"].mean()) if len(sub) else None
        )
        row["soma_change_bn"] = float(
            (s["treasuries"][:e0].iloc[-1] - s["treasuries"][:s0].iloc[-1]) / 1e9
        )
        eps.append(row)
    out["episodes"] = eps
    save("section6", out)


# -------------------------------------------------------------------------------------------------------- 7 volatility
def section7() -> None:
    ys = pd.concat(
        [fred(k).rename(k) for k in ("DGS2", "DGS5", "DGS10", "DGS30")], axis=1
    ).dropna()
    dy = ys.diff().dropna() * 100
    rv = dy.rolling(21).std() * np.sqrt(252)  # bp a year of the daily changes
    per = {
        "1993-1999": ("1993", "1999"),
        "2000-2009": ("2000", "2009"),
        "2010-2019": ("2010", "2019"),
        "2020-2025": ("2020", "2025"),
    }
    tab = {}
    for k, (a, b) in per.items():
        x = rv[a:b]
        tab[k] = {
            c: {
                "mean": float(x[c].mean()),
                "median": float(x[c].median()),
                "p95": float(x[c].quantile(0.95)),
            }
            for c in x
        }
    tab["all_ex_2020_02_04"] = {
        c: {
            "mean": float(without(rv, COVID)[c].mean()),
            "median": float(without(rv, COVID)[c].median()),
            "p95": float(without(rv, COVID)[c].quantile(0.95)),
        }
        for c in rv
    }
    pr = panel()["ret"]
    spy = pr["SPY"].dropna()
    rvs = spy.rolling(21).std() * np.sqrt(252) * 100
    out = {
        "rv_by_period": tab,
        "rv10_series": [
            [str(i.date()), float(v)]
            for i, v in rv["DGS10"].dropna().iloc[::10].items()
        ],
        "spy_rv_series": [
            [str(i.date()), float(v)] for i, v in rvs.dropna().iloc[::10].items()
        ],
    }
    # stress episodes: SPY 10% below its 252-session high; ends when back within 5% of the high
    px = (1 + spy).cumprod()
    hi = px.rolling(252, min_periods=60).max()
    dd = px / hi - 1
    eps, in_ep, start = [], False, None
    for d, v in dd.items():
        if not in_ep and v <= -0.10:
            in_ep, start = True, d
            peak = (
                px[:d].idxmax()
                if False
                else px[
                    (px.index >= d - pd.Timedelta(days=370)) & (px.index <= d)
                ].idxmax()
            )
        elif in_ep and v >= -0.05:
            eps.append((peak, start, d))
            in_ep = False
    if in_ep:
        eps.append((peak, start, dd.index[-1]))
    merged = {}
    for (
        peak,
        cross,
        end,
    ) in eps:  # one episode per equity peak: first crossing, last recovery
        if peak in merged:
            merged[peak] = (peak, merged[peak][1], end)
        else:
            merged[peak] = (peak, cross, end)
    eps = list(merged.values())
    y10 = fred("DGS10")
    ch21 = (y10 - y10.shift(21)) * 100
    rows = []
    for peak, cross, end in eps:
        seg = px[peak:end]
        low = seg.idxmin()
        win = ch21[
            (ch21.index >= peak - pd.Timedelta(days=90))
            & (ch21.index <= cross + pd.Timedelta(days=90))
        ]
        hit = win[win.abs() >= 50]
        first = hit.index[0] if len(hit) else None
        sess = list(px.index)
        rows.append(
            {
                "equity_peak": str(peak.date()),
                "crossed_minus_10": str(cross.date()),
                "low": str(low.date()),
                "depth": float(seg.min() / px[peak] - 1),
                "back_within_5pct": str(end.date()),
                "bond_move_date": str(first.date()) if first is not None else None,
                "bond_move_bp_21d": float(hit.iloc[0]) if first is not None else None,
                "sessions_bond_vs_cross": (sess.index(first) - sess.index(cross))
                if first is not None and first in px.index
                else None,
                "y10_change_peak_to_low_bp": float(
                    (y10[:low].iloc[-1] - y10[:peak].iloc[-1]) * 100
                ),
                "ief_ret_peak_to_low": float(
                    (1 + pr["IEF"][peak:low].iloc[1:]).prod() - 1
                )
                if pr["IEF"][:peak].notna().any()
                else None,
                "tlt_ret_peak_to_low": float(
                    (1 + pr["TLT"][peak:low].iloc[1:]).prod() - 1
                )
                if pr["TLT"][:peak].notna().any()
                else None,
                "largest_daily_10y_move_bp_in_episode": float(
                    (y10.diff() * 100)[peak:low].abs().max()
                ),
            }
        )
    out["stress"] = rows
    save("section7", out)


# --------------------------------------------------------------------------- charts added after the first run (lead)
#: the official 30-year constant maturity was discontinued on 2002-02-18 and came back on 2006-02-09 (Federal Reserve
#: H.15, note 9); FRED carries values between without saying how they were made, and the series steps on both days
DGS30_STEPS = ("2002-02-19", "2006-02-09")


def section_charts() -> None:
    """Series behind the charts of 2026-12-22 (yields, yield and CPI, daily shape, drawdowns) and the two steps of the
    30-year yield. The same inputs and windows as the tables; description only."""
    out = {}
    months = pd.period_range("1993-01", LAST_MONTH, freq="M")
    ys = {k: fred(k) for k in ("DGS2", "DGS10", "DGS30")}
    mm = pd.DataFrame({k: monthly_mean(v) for k, v in ys.items()}).reindex(months)
    out["yields_monthly"] = {
        "month": [str(m) for m in months],
        **{k: mm[k].round(3).tolist() for k in mm},
    }
    y10 = mm["DGS10"] / 100
    low = y10.idxmin()
    high = y10[low:].idxmax()
    yoy = (
        fred("CPIAUCSL")
        .pipe(lambda s: s.set_axis(s.index.to_period("M")))
        .pct_change(12)
        .reindex(months)
    )
    peak = yoy.idxmax()
    out["quoted"] = {
        "y10_first": [str(months[0]), float(y10.iloc[0])],
        "y10_low": [str(low), float(y10[low])],
        "y10_high_after_low": [str(high), float(y10[high])],
        "y10_last": [str(months[-1]), float(y10.iloc[-1])],
        "y10_fall": float(y10.iloc[0] - y10[low]),
        "y10_after_a_second_fall": float(y10.iloc[-1] - (y10.iloc[0] - y10[low])),
        "cpi_peak": [str(peak), float(yoy[peak])],
        "y10_at_cpi_peak": float(y10[peak]),
        "cpi_last": [str(months[-1]), float(yoy.iloc[-1])],
        "months_y10_above_cpi": [int((y10 > yoy).sum()), len(months)],
        "breakeven_at_cpi_peak": float(monthly_mean(fred("T10YIE"))[peak]) / 100,
    }
    real = monthly_mean(fred("DFII10"))[: months[-1]] / 100
    out["quoted"]["real10_low"] = [str(real.idxmin()), float(real.min())]
    out["quoted"]["real10_last"] = [str(real.index[-1]), float(real.iloc[-1])]
    # what the fall of the yield added to the coupon: duration of IEF times the fall, spread over the years (rough)
    dur = next(
        r["duration"]
        for r in json.loads((OUT / "section1.json").read_text())["duration"]
        if r["etf"] == "IEF"
    )
    years = (low - months[0]).n / 12
    out["quoted"]["y10_mean_to_low"] = float(y10[:low].mean())
    out["quoted"]["price_gain_of_the_fall"] = dur * out["quoted"]["y10_fall"]
    out["quoted"]["price_gain_per_year"] = dur * out["quoted"]["y10_fall"] / years
    out["quoted"]["years_to_low"] = years
    # the two steps of the 30-year series beside the 10-year yield of the same day, and what they do to the policy table,
    # the components and the TLT duration
    d = {k: v.diff() * 100 for k, v in ys.items()}
    out["dgs30_steps"] = {
        s: {"y30_bp": float(d["DGS30"][s]), "y10_bp": float(d["DGS10"][s])}
        for s in DGS30_STEPS
    }
    for cycle, step in (("cut 2001-03", 0), ("hike 2004-06", 1)):
        a, b = (pd.Timestamp(x) for x in POLICY[cycle])
        whole = float((ys["DGS30"][:b].iloc[-1] - ys["DGS30"][:a].iloc[-1]) * 100)
        out[f"y30_bp {cycle}"] = {
            "as_published": whole,
            "without_the_step": whole - float(d["DGS30"][DGS30_STEPS[step]]),
        }
    four = pd.concat(
        [fred(k).rename(k) for k in ("DGS2", "DGS5", "DGS10", "DGS30")], axis=1
    )
    dy = four.dropna().diff().dropna() * 100
    out["first_component_without_the_steps"] = [
        float(w.max() / w.sum())
        for w in (
            np.linalg.eigvalsh(np.cov(x.to_numpy().T))
            for x in (dy, dy.drop(pd.to_datetime(list(DGS30_STEPS))))
        )
    ]
    after = pd.Period("2006-03", "M")
    fit = ex.ols_nw(
        etf_monthly()["TLT"][after:],
        (month_end(ys["DGS30"]).diff() / 100).rename("dy").to_frame()[after:],
        3,
    )
    out["tlt_duration_from_2006_03"] = -float(fit["coef"]["dy"])
    # daily shape against the normal curve, same days for the three funds
    r = panel()["ret"][["IEF", "TLT", "SPY"]].dropna()
    z = (r - r.mean()) / r.std()
    edges = np.arange(-12.25, 12.26, 0.5)
    out["shape"] = {
        "first": str(r.index[0].date()),
        "last": str(r.index[-1].date()),
        "days": len(r),
        "edges": edges.tolist(),
        "count": {t: np.histogram(z[t], edges)[0].tolist() for t in z},
        "beyond_4sd": {t: int((z[t].abs() > 4).sum()) for t in z},
        "normal_beyond_4sd": float(len(r) * 6.334e-5),
        "worst": {
            t: [str(z[t].idxmin().date()), float(r[t].min()), float(z[t].min())]
            for t in z
        },
    }
    # drawdown from the highest close so far, every trading day since the bond funds exist
    g = (1 + r).cumprod()
    dd = g / g.cummax().clip(lower=1.0) - 1
    out["drawdown"] = {
        "day": [str(x.date()) for x in dd.index],
        **{t: dd[t].round(4).tolist() for t in dd},
    }
    out["days_10pct_below_high"] = {t: float((dd[t] <= -0.10).mean()) for t in dd}
    OUT.mkdir(exist_ok=True)
    (OUT / "charts.json").write_text(
        json.dumps(_clean(out), separators=(",", ":")) + "\n"
    )
    print("wrote charts")


if __name__ == "__main__":
    which = sys.argv[1:] or ["1", "2", "3", "4", "5", "6", "7", "_charts"]
    for w in which:
        globals()[f"section{w}"]()
