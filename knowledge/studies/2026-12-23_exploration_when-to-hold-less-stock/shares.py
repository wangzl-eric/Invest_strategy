"""US stocks, when to hold less (G279, 2026-12-23): the gauges of eight cards, the falls, and US stocks themselves.

Every rule is fixed in ``exploration_plan.md``, committed before any data was loaded. Description only: no return after a
gauge switched is computed. Everything is cut at 2025-09-30 when loaded; no stock or yield before 1993. VIX comes from
FRED and leaves this file only as counts, shares of a quarter and dates.

Run: PYTHONPATH=. python knowledge/studies/2026-12-23_exploration_when-to-hold-less-stock/shares.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from core.paths import shared_root

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "results"
LAKE = shared_root() / "data_lake/clean"
RUNS = shared_root() / "data/signal_runs"
START, CUT = pd.Timestamp("1993-01-29"), pd.Timestamp("2025-09-30")
FALL = 0.10
TARGET = 0.10  # every comparison of return series: 10% volatility a year, above cash

#: key, name on the page, what the card then does with stock
GAUGES = {
    "trend": "趋势向下",
    "rv_high": "波动很高",
    "rv_above": "波动高于长期平均",
    "term": "恐慌曲线倒挂",
    "spike": "恐慌突然升高",
    "drawdown": "已经跌了一成",
    "sbcorr": "股债一起动",
    "near_high": "涨到一年高位",
    "crowded": "触发点挤在一起",
}
EQUITY = ["SPY", "IWM", "EFA", "EEM", "EWJ"]  # the stock funds of the recorded books
OTHERS = ["IWM", "EFA", "EEM", "IEF", "TLT", "GLD", "GSG"]
HIKES = [("1994-02-04", "1995-02-01"), ("1999-06-30", "2000-05-16"), ("2004-06-30", "2006-06-29"),
         ("2015-12-16", "2018-12-19"), ("2022-03-16", "2023-07-26")]  # fmt: skip
CUTS = [("1995-07-06", "1996-01-31"), ("1998-09-29", "1998-11-17"), ("2001-01-03", "2003-06-25"),
        ("2007-09-18", "2008-12-16"), ("2019-07-31", "2020-03-15"), ("2024-09-18", "2025-09-30")]  # fmt: skip
#: the recorded condition tests: run, name on the page, card, name of the book without the gauge
BOOKS = [
    ("cond_trend_gate_equity_rp", "趋势", "IDEA-037", "五只股票基金"),
    ("cond_vix_term_gate_equity_rp", "恐慌曲线", "IDEA-047", "五只股票基金"),
    ("cond_rv_stress_gate_equity_rp", "实际波动", "IDEA-047", "五只股票基金"),
    ("cond_thresh_disp_gate_track_a_rp", "触发点", "IDEA-036", "十八只各类基金"),
    ("cond_vol_blend_track_a_rp", "两种速度的波动", "IDEA-048", "十八只各类基金"),
    ("cond_sbcorr_gate_6040_bond_leg", "股债相关", "IDEA-001", "六成股票四成国债"),
]


# ------------------------------------------------------------------------------------------------------------ inputs
def fund(symbol: str) -> pd.Series:
    """The total-return index of one ETF, from its first session (not before 1993-01-29) to 2025-09-30."""
    f = pd.read_parquet(
        LAKE / f"yfinance/bars/etf_us/1d/symbol={symbol}/part-000.parquet",
        columns=["session_date", "tr_index"],
    )
    x = pd.Series(
        f["tr_index"].astype(float).to_numpy(), pd.DatetimeIndex(f["session_date"])
    )
    return x.sort_index().loc[START:CUT]


def fred(series: str) -> pd.Series:
    first = "1992-01-01" if series == "CPIAUCSL" else "1993-01-01"
    f = pd.read_parquet(
        LAKE / f"fred/macro/global/native/series_id={series}/part-000.parquet"
    )
    x = pd.Series(f["value"].astype(float).to_numpy(), pd.DatetimeIndex(f["date"]))
    return x.dropna().sort_index().loc[first:CUT]


def run_file(run: str, name: str) -> pd.DataFrame:
    """One saved signal, weight or book-return file of a recorded run (never its forward returns)."""
    if any(w in name for w in ("fwd_", "ic_daily", "adj_open", "open_to_open")):
        raise ValueError(
            f"{name} holds returns after the signal; this study does not open it"
        )
    return pd.read_parquet(next((RUNS / run).glob(f"*/stages/{name}.parquet"))).loc[
        :CUT
    ]


def load() -> dict:
    spy = fund("SPY")
    days = spy.index
    bill = fred("DTB3").reindex(days.union(fred("DTB3").index)).ffill().reindex(days)
    gap = days.to_series().diff().dt.days
    cash = (bill.shift(1) / 100 * gap / 360).fillna(0.0)
    return {
        "days": days,
        "spy": spy,
        "ret": spy.pct_change(),
        "cash": cash,
        "funds": {s: fund(s) for s in OTHERS},
        "vix": fred("VIXCLS").reindex(days).ffill(limit=3),
        "vix3m": fred("VXVCLS").reindex(days).ffill(limit=3),
        "fred": {
            s: fred(s)
            for s in ("CPIAUCSL", "DGS10", "DFII10", "BAA10Y", "DTWEXBGS", "DFF")
        },
    }


# ------------------------------------------------------------------------------------------------------------ gauges
def annual_vol(r: pd.Series, n: int) -> pd.Series:
    return r.rolling(n, min_periods=n).std() * np.sqrt(252)


def gauges(d: dict) -> pd.DataFrame:
    """Each gauge as 1 (on), 0 (off) or missing (cannot be read yet), at the close of each session."""
    spy, r, days = d["spy"], d["ret"], d["days"]
    out = {}

    def flag(cond, known):
        return cond.astype(float).where(known)

    bills = (1 + d["cash"]).cumprod()
    lead = spy / spy.shift(252) - bills / bills.shift(252)
    out["trend"] = flag(lead < 0, lead.notna())
    v21 = annual_vol(r, 21)
    lim = v21.expanding(756).quantile(0.975)
    out["rv_high"] = flag(v21 > lim, lim.notna() & v21.notna())
    v63 = annual_vol(r, 63)
    mean = v63.rolling(2520, min_periods=756).mean()
    out["rv_above"] = flag(v63 > mean, mean.notna())
    ratio = d["vix"] / d["vix3m"]
    out["term"] = flag(ratio > 1.10, ratio.notna())
    jump = np.log(d["vix"] / d["vix"].rolling(252, min_periods=252).median())
    out["spike"] = flag(jump > 0.2, jump.notna())
    high = spy.rolling(252, min_periods=252).max()
    low = spy.rolling(252, min_periods=252).min()
    out["drawdown"] = flag(spy / high - 1 <= -0.10, high.notna())
    tlt = d["funds"]["TLT"].pct_change()
    rho = pd.concat([r, tlt], axis=1).dropna()
    rho = (
        rho.iloc[:, 0].rolling(126, min_periods=126).corr(rho.iloc[:, 1]).reindex(days)
    )
    out["sbcorr"] = flag(rho > 0, rho.notna())
    place = (spy - low) / (high - low)
    out["near_high"] = flag(place >= 0.9, place.notna())
    pct = run_file(
        "cond_thresh_disp_gate_track_a_rp", "02_features/conditioner_forecast"
    )
    pct = pct.iloc[:, 0].reindex(days)
    out["crowded"] = flag(pct < 0.20, pct.notna())
    return pd.DataFrame(out)


def spells(x: pd.Series) -> int:
    x = x.dropna()
    return int(((x == 1) & (x.shift(1) != 1)).sum())


def switches(d: dict, g: pd.DataFrame) -> dict:
    rows, year, quarter = [], {}, {}
    for k in g:
        x = g[k].dropna()
        p = x.index.to_period("M")
        month = x.groupby(p)
        full = month.count() >= 15
        last, share = month.last()[full], month.mean()[full]
        fifth, tenth = month.nth(4), month.nth(9)
        fifth.index, tenth.index = (
            fifth.index.to_period("M"),
            tenth.index.to_period("M"),
        )
        sp = spells(x)
        rows.append(
            {
                "key": k,
                "name": GAUGES[k],
                "from": x.index[0],
                "to": x.index[-1],
                "sessions": len(x),
                "on": int(x.sum()),
                "share": x.mean(),
                "spells": sp,
                "mean_spell": x.sum() / sp if sp else None,
                "month_ends": int(full.sum()),
                "month_ends_on": int(last.sum()),
                "share_month_end": last.mean(),
                "share_5th": fifth[full].mean(),
                "share_10th": tenth[full].mean(),
                "months_touched": int((share > 0).sum()),
                "touched_not_at_end": int(((share > 0) & (last == 0)).sum()),
                "month_end_against_most": int(((share > 0.5) != (last == 1)).sum()),
            }
        )
        year[k] = {int(y): v for y, v in x.groupby(x.index.year).mean().items()}
        quarter[k] = {
            str(q): v for q, v in x.groupby(x.index.to_period("Q")).mean().items()
        }
    return {"rows": rows, "year": year, "quarter": quarter}


def agreement(g: pd.DataFrame) -> dict:
    """Row on: how often the column is on as well; ``lift`` divides it by the column's own share on common days."""
    cells = []
    for a in g:
        for b in g:
            if a == b:
                continue
            both = g[[a, b]].dropna()
            on = both[both[a] == 1]
            cells.append(
                {
                    "a": a,
                    "b": b,
                    "common": len(both),
                    "a_on": len(on),
                    "b_given_a": on[b].mean() if len(on) else None,
                    "b_share": both[b].mean(),
                    "phi": both[a].corr(both[b]),
                    "from": both.index[0],
                }
            )
    # the five "stress" gauges on days all can be read
    s = g[["trend", "rv_high", "term", "spike", "drawdown"]].dropna()
    n = s.sum(axis=1)
    return {
        "cells": cells,
        "count_from": s.index[0],
        "count_sessions": len(s),
        "count_share": {
            int(k): v for k, v in n.value_counts(normalize=True).sort_index().items()
        },
        "any": float((n >= 1).mean()),
        "all": int((n == 5).sum()),
        "all_years": sorted({int(y) for y in n[n == 5].index.year}),
    }


# ------------------------------------------------------------------------------------------------------------- falls
def falls(close: pd.Series) -> list:
    """The rule of 2026-12-22_exploration_selloff-end: from a 252-session high, counted 10% below, over at the next."""
    high = close.rolling(252, min_periods=1).max()
    out, peak, counted = [], close.index[0], False
    for day, value in close.items():
        if value >= high[day] and (counted or abs(value - close[peak]) > 1e-9):
            if counted:
                low = close[peak:day].idxmin()
                out.append({"high": peak, "low": low, "over": day})
                counted = False
            peak = day
        elif value / close[peak] - 1 <= -FALL:
            counted = True
    if counted:
        low = close[peak:].idxmin()
        out.append({"high": peak, "low": low, "over": None})
    days = close.index
    for f in out:
        after = close[f["low"] :]
        back = after[after >= close[f["high"]]]
        f["back"] = back.index[0] if len(back) else None
        f["depth"] = close[f["low"]] / close[f["high"]] - 1
        i, j = days.get_loc(f["high"]), days.get_loc(f["low"])
        f["down_sessions"] = j - i
        f["back_sessions"] = (
            days.get_loc(f["back"]) - j if f["back"] is not None else None
        )
        seg = close[f["high"] : f["low"]]
        hit = seg[seg / close[f["high"]] - 1 <= -FALL]
        f["ten_day"] = hit.index[0]
        f["ten_sessions"] = days.get_loc(hit.index[0]) - i
    return out


def timing(d: dict, g: pd.DataFrame, fs: list) -> dict:
    """First alarm after each high (sessions, and the loss already made), and sessions from the low to the switch-off."""
    spy, days = d["spy"], d["days"]
    rows = []
    for f in fs:
        i, j = days.get_loc(f["high"]), days.get_loc(f["low"])
        for k in ("trend", "rv_high", "rv_above", "term", "spike", "drawdown"):
            x = g[k]
            if pd.isna(x.iloc[i]):
                rows.append({"high": f["high"], "gauge": k, "state": "unreadable"})
                continue
            seg = x.iloc[i : j + 1]
            on = seg[seg == 1]
            row = {"high": f["high"], "gauge": k, "on_at_high": bool(x.iloc[i] == 1)}
            if not len(on):
                rows.append({**row, "state": "never"})
                continue
            first = on.index[0]
            row |= {
                "state": "on",
                "first": first,
                "sessions": days.get_loc(first) - i,
                "lost": spy[first] / spy.iloc[i] - 1,
                "share_down": seg.mean(),
            }
            later = x.iloc[j:]
            off = later[later == 0]
            row["on_at_low"] = bool(x.iloc[j] == 1)
            row["off_after_low"] = days.get_loc(off.index[0]) - j if len(off) else None
            rows.append(row)
    summary = {}
    t = pd.DataFrame(rows)
    for k, x in t.groupby("gauge"):
        on = x[x.state == "on"]
        fresh = on[~on.on_at_high.astype(bool)]
        low = on[on.on_at_low.astype(bool)]
        summary[k] = {
            "readable": int((x.state != "unreadable").sum()),
            "came_on": len(on),
            "already_on": int(on.on_at_high.astype(bool).sum()),
            "median_sessions": fresh.sessions.median(),
            "mean_sessions": fresh.sessions.mean(),
            "median_lost": fresh.lost.median(),
            "mean_lost": fresh.lost.mean(),
            "on_at_low": len(low),
            "median_off": low.off_after_low.median(),
            "mean_off": low.off_after_low.mean(),
        }
    return {"rows": rows, "summary": summary}


def phases(d: dict, g: pd.DataFrame, fs: list) -> dict:
    """Share of sessions on while falling, while climbing back to the old high, and otherwise."""
    p = pd.Series("other", index=d["days"])
    for f in fs:  # a later fall inside an unfinished climb takes over
        end = f["back"] if f["back"] is not None else d["days"][-1]
        p.loc[f["low"] : end] = "climb"
    for f in fs:
        p.loc[f["high"] : f["low"]] = "fall"
    p = p.loc[: d["days"][-1]]
    out = {"sessions": p.value_counts().to_dict(), "share": {}}
    for k in g:
        x = g[k].dropna()
        out["share"][k] = {
            s: float(x[p.reindex(x.index) == s].mean())
            for s in ("fall", "climb", "other")
        }
        out["share"][k]["from"] = x.index[0]
    return out


# ------------------------------------------------------------------------------------------------------- stock held
def dials(d: dict, fs: list) -> dict:
    r = d["ret"]
    v63 = annual_vol(r, 63)
    fast = np.sqrt((r**2).ewm(span=35, min_periods=35).mean() * 252)
    slow = v63.rolling(2520, min_periods=756).mean()
    blend = 0.7 * fast + 0.3 * slow
    s = pd.DataFrame(
        {"plain": (0.15 / v63).clip(upper=1), "blend": (0.15 / blend).clip(upper=1)}
    ).dropna()
    down = pd.Series(False, index=d["days"])
    for f in fs:
        down.loc[f["high"] : f["low"]] = True
    down = down.reindex(s.index)
    return {
        "from": s.index[0],
        "mean": s.mean().to_dict(),
        "in_falls": s[down].mean().to_dict(),
        "outside": s[~down].mean().to_dict(),
        "month_change": s.groupby(s.index.to_period("M"))
        .last()
        .diff()
        .abs()
        .mean()
        .to_dict(),
        "year": {
            c: {int(y): v for y, v in s[c].groupby(s.index.year).mean().items()}
            for c in s
        },
        "corr": s["plain"].corr(s["blend"]),
    }


def held(d: dict, g: pd.DataFrame) -> dict:
    """Average amount of stock under each rule: the plain gauge on SPY, and the recorded books' own saved weights."""
    plain = {k: 1 - g[k].mean() for k in ("trend", "rv_high", "term")}
    plain["crowded"] = 1 - 0.5 * g["crowded"].mean()
    rec = {}
    for run, name, card, base in BOOKS:
        a, b = (
            run_file(run, f"03_scores/weights_{x}").dropna(how="all")
            for x in ("gated", "ungated")
        )
        live = b[[c for c in b if c in EQUITY]].sum(axis=1) > 0
        ends = b.index[live].to_series().groupby(b.index[live].to_period("M")).last()
        cols = [c for c in b if c in EQUITY]
        x, y = a.loc[ends, cols].sum(axis=1), b.loc[ends, cols].sum(axis=1)
        row = {"card": card, "name": name, "with": x.mean(), "without": y.mean(), "from": ends.iloc[0],
               "to": ends.iloc[-1], "months": len(ends),
               "cash_with": a.loc[ends, [c for c in a if c in ("SGOV", "BIL")]].sum(axis=1).mean(),
               "cash_without": b.loc[ends, [c for c in b if c in ("SGOV", "BIL")]].sum(axis=1).mean(),
               "short_bonds_without": b.loc[ends, [c for c in b if c == "SHY"]].sum(axis=1).mean()}  # fmt: skip
        if run.startswith("cond_sbcorr"):
            row |= {
                "bond_with": a.loc[ends, "IEF"].mean(),
                "bond_without": b.loc[ends, "IEF"].mean(),
            }
        rec[run] = row
    return {"plain": plain, "recorded": rec}


def saved_agreement(d: dict, g: pd.DataFrame) -> dict:
    """My plain gauges against the gauges the recorded runs saved, on common sessions."""
    out = {}
    gate = run_file("cond_trend_gate_equity_rp", "02_features/gate")["SPY"].reindex(
        g.index
    )
    raw = {
        "trend": (gate <= 0.0).astype(float).where(gate.notna()),
        "term": run_file("cond_vix_term_gate_equity_rp", "02_features/gate")["SPY"].reindex(g.index).rsub(1),
        "rv_high": run_file("cond_rv_stress_gate_equity_rp", "02_features/gate")["SPY"].reindex(g.index).rsub(1),
        "sbcorr": run_file("cond_sbcorr_gate_6040_bond_leg", "02_features/gate")["IEF"].reindex(g.index).rsub(1),
        "near_high": (run_file("trend_saturation_track_a_idea040", "02_features/trend_position")["SPY"]
                      .reindex(g.index)),
    }  # fmt: skip
    pos = raw.pop("near_high")
    raw["near_high"] = (
        (pos >= pos.quantile(1 - g["near_high"].reindex(pos.dropna().index).mean()))
        .astype(float)
        .where(pos.notna())
    )
    for k, x in raw.items():
        both = pd.concat([g[k], x], axis=1).dropna()
        both.columns = ["mine", "saved"]
        out[k] = {"sessions": len(both), "same": float((both.mine == both.saved).mean()),
                  "mine_on": both.mine.mean(), "saved_on": both.saved.mean(), "corr": both.mine.corr(both.saved),
                  "from": both.index[0], "to": both.index[-1]}  # fmt: skip
    return out


def low_beta() -> dict:
    """IDEA-008: the saved betas. Who was low, how far apart, how stable from one year end to the next."""
    b = run_file("bab_equity_xs_idea008", "02_features/fp_beta")
    m = b.groupby(b.index.to_period("M")).last()
    m = m[m.notna().sum(axis=1) >= 6]
    half = m.lt(m.median(axis=1), axis=0).where(m.notna())
    ye = m[m.index.month == 12]
    stay = [ye.iloc[i].rank().corr(ye.iloc[i - 1].rank()) for i in range(1, len(ye))]
    return {
        "from": str(m.index[0]),
        "to": str(m.index[-1]),
        "months": len(m),
        "mean_beta": m.mean().sort_values().to_dict(),
        "low_half": half.mean().sort_values(ascending=False).to_dict(),
        "spread": float((m.max(axis=1) - m.min(axis=1)).mean()),
        "year_rank_corr": float(np.nanmean(stay)),
        "last": m.iloc[-1].sort_values().to_dict(),
    }


# ----------------------------------------------------------------------------------------------- recorded books again
def monthly(r: pd.Series) -> pd.Series:
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return m


def same_vol(excess: pd.Series, market: pd.Series) -> dict:
    """Return above cash scaled to 10% volatility over the whole window (display only)."""
    k = TARGET / (excess.std() * np.sqrt(252))
    x = excess * k
    wealth = (1 + x).cumprod()
    mx, mm = monthly(x), monthly(market.reindex(x.index))
    n = max(1, int(round(len(mm) / 10)))
    worst = mm.nsmallest(n).index
    return {
        "scale": k,
        "vol": excess.std() * np.sqrt(252),
        "sharpe": excess.mean() / excess.std() * np.sqrt(252),
        "maxdd": float((wealth / wealth.cummax().clip(lower=1) - 1).min()),
        "worst_tenth": mx.loc[worst].mean(),
        "worst_tenth_median": mx.loc[worst].median(),
        "worst_n": n,
        "months": len(mm),
        "beta": excess.cov(market.reindex(excess.index))
        / market.reindex(excess.index).var(),
    }


def stock_at_same_vol(run: str, which: str, days, k: float, market: pd.Series) -> dict:
    """Average share of money in stocks once the book is scaled by ``k``, over all days and inside the market's worst
    tenth of months (the weights set at a close count from the next session). The months are picked by the market.
    """
    w = run_file(run, f"03_scores/weights_{which}").dropna(how="all")
    w = w[[c for c in w if c in EQUITY]].sum(axis=1)
    held = w.reindex(market.index.union(w.index)).ffill().shift(1).reindex(days)
    mm = monthly(market.reindex(days))
    bad = days.to_period("M").isin(mm.nsmallest(max(1, int(round(len(mm) / 10)))).index)
    return {"stock_same_vol": k * held.mean(), "stock_same_vol_worst": k * held[bad].mean()}  # fmt: skip


def books(d: dict) -> dict:
    out = {}
    market = (d["ret"] - d["cash"]).dropna()
    for run, name, card, base in BOOKS:
        row = {"card": card, "name": name, "base": base}
        for w in ("gated", "ungated"):
            x = run_file(run, f"05_portfolio/returns_{w}")["value"].dropna()
            x = (x - d["cash"].reindex(x.index)).dropna()
            row[w] = same_vol(x, market)
            k = row[w]["scale"]
            total = (
                1 + k * x + d["cash"].reindex(x.index)
            ).cumprod()  # the same bets, interest on cash added
            dd = total / total.cummax().clip(lower=1) - 1
            row[w] |= {
                "maxdd_with_interest": float(dd.min()),
                "maxdd_with_interest_low": dd.idxmin(),
            }
            above = (1 + k * x).cumprod()
            dd = above / above.cummax().clip(lower=1) - 1
            row[w] |= {
                "maxdd_low": dd.idxmin(),
                "maxdd_high": above[: dd.idxmin()].idxmax(),
            }
            row["from"], row["to"] = x.index[0], x.index[-1]
            row[w] |= stock_at_same_vol(run, w, x.index, k, market)
        v = json.loads(
            next((RUNS / run).glob("*/stages/06_verdict/verdict.json")).read_text()
        )
        # the book without the gauge, made smaller until it moves with the S&P 500 as little as the gated one
        x = run_file(run, "05_portfolio/returns_ungated")["value"].dropna()
        x = (x - d["cash"].reindex(x.index)).dropna()
        down = (row["gated"]["beta"] * row["gated"]["scale"]) / row["ungated"]["beta"]
        mm = monthly(market.reindex(x.index))
        bad = mm.nsmallest(max(1, int(round(len(mm) / 10)))).index
        row["ungated_worst_tenth_same_beta"] = monthly(x * down).loc[bad].mean()
        row["verdict_keys"] = {
            k: v[k] for k in v if isinstance(v[k], (str, int, float, bool))
        }
        out[run] = row
    return out


# --------------------------------------------------------------------------------------------------------- US stocks
def moments(x: pd.Series) -> dict:
    z = (x - x.mean()) / x.std()
    return {
        "n": len(x),
        "mean": x.mean(),
        "median": x.median(),
        "sd": x.std(),
        "skew": float((z**3).mean()),
        "excess_kurtosis": float((z**4).mean() - 3),
        "up_share": float((x > 0).mean()),
        "beyond3": int((z.abs() > 3).sum()),
        "below3": int((z < -3).sum()),
        "normal_beyond3": len(x) * 0.0026998,
        "beyond4": int((z.abs() > 4).sum()),
        "normal_beyond4": len(x) * 6.334e-5,
        "p1": x.quantile(0.01),
        "p5": x.quantile(0.05),
        "p95": x.quantile(0.95),
        "p99": x.quantile(0.99),
    }


def shape(d: dict) -> dict:
    r = d["ret"].dropna()
    m = monthly(
        r
    )  # 1993-02 is the first full month; the first return is dated 1993-02-01
    hist = {}
    for key, x, lo, hi, step in (
        ("day", r, -0.12, 0.15, 0.005),
        ("month", m, -0.18, 0.14, 0.01),
    ):
        edges = np.round(np.arange(lo, hi + step / 2, step), 4)
        n, _ = np.histogram(x, edges)
        cdf = 0.5 * (
            1 + np.vectorize(math.erf)((edges - x.mean()) / x.std() / np.sqrt(2))
        )
        hist[key] = {"edges": edges.tolist(), "count": n.tolist(), "normal": (np.diff(cdf) * len(x)).tolist(),
                     "outside": int(len(x) - n.sum())}  # fmt: skip
    a = r.abs()
    lags = list(range(1, 253))
    acf = {"abs": [a.autocorr(k) for k in lags], "ret": [r.autocorr(k) for k in lags]}
    no_big = a.where((a.index < "2008-09-01") | (a.index > "2009-06-30")).where(
        (a.index < "2020-02-20") | (a.index > "2020-04-30")
    )
    best = r.nlargest(10)
    worst = r.nsmallest(10)
    big = pd.concat([best, worst])
    big_days = r[a > 0.03]
    return {
        "from": r.index[0],
        "to": r.index[-1],
        "day": moments(r),
        "month": moments(m),
        "hist": hist,
        "acf_lags": [1, 5, 21, 63, 126, 252],
        "acf_abs": {k: acf["abs"][k - 1] for k in (1, 5, 21, 63, 126, 252)},
        "acf_ret": {k: acf["ret"][k - 1] for k in (1, 5, 21, 63, 126, 252)},
        "acf_abs_no_crises": {
            k: no_big.corr(no_big.shift(k)) for k in (1, 5, 21, 63, 126, 252)
        },
        "acf_curve": {k: [round(v, 4) for v in x] for k, x in acf.items()},
        "band": 2 / np.sqrt(len(r)),
        "worst_days": [{"date": i, "ret": v} for i, v in worst.items()],
        "best_days": [{"date": i, "ret": v} for i, v in best.items()],
        "big_in_2008_2020": int(sum(i.year in (2008, 2020) for i in big.index)),
        "best_within_worst_2w": int(
            sum(min(abs((i - j).days) for j in worst.index) <= 14 for i in best.index)
        ),
        "days_over_3pct": len(big_days),
        "days_over_3pct_years": {
            int(k): int(v)
            for k, v in big_days.groupby(big_days.index.year).size().items()
        },
        "worst_months": [
            {"month": str(i), "ret": v} for i, v in m.nsmallest(10).items()
        ],
        "best_months": [{"month": str(i), "ret": v} for i, v in m.nlargest(10).items()],
        "vol_by_year": {
            int(k): v for k, v in (r.groupby(r.index.year).std() * np.sqrt(252)).items()
        },
        "year_return": {
            int(k): v for k, v in ((1 + r).groupby(r.index.year).prod() - 1).items()
        },
    }


def nber() -> list:
    y = yaml.safe_load((ROOT / "knowledge/shared/eda/nber_cycles.yaml").read_text())
    return [
        {k: str(c[k]) for k in ("peak", "trough")}
        for c in y["recessions"]
        if str(c["peak"]) >= "1993"
    ]


def months_apart(a: pd.Timestamp, b: pd.Period) -> int:
    """Months from b to a (negative: a came first)."""
    p = a.to_period("M")
    return (p.year - b.year) * 12 + p.month - b.month


def macro(d: dict, fs: list) -> dict:
    r = d["ret"].dropna()
    ex = (d["ret"] - d["cash"]).dropna()
    m, mx = monthly(r), monthly(ex)
    p = mx.index
    f = d["fred"]
    # recessions
    rec, inrec = [], pd.Series(False, index=p)
    firsts = {"2001-03": "2001-01-03", "2007-12": "2007-09-18", "2020-02": "2019-07-31"}
    for c in nber():
        a, b = pd.Period(c["peak"], "M"), pd.Period(c["trough"], "M")
        inrec |= (p > a) & (p <= b)
        fall = [
            x
            for x in fs
            if x["low"].to_period("M") >= a - 3 and x["high"].to_period("M") <= b
        ]
        big = min(fall, key=lambda x: x["depth"])
        win = f["BAA10Y"][
            (big["high"] - pd.DateOffset(months=6)) : (
                big["low"] + pd.DateOffset(months=9)
            )
        ]
        spread_day = win.idxmax()
        rec.append(
            {
                "peak": c["peak"],
                "trough": c["trough"],
                "stock_high": big["high"],
                "stock_low": big["low"],
                "depth": big["depth"],
                "high_vs_peak": months_apart(big["high"], a),
                "low_vs_trough": months_apart(big["low"], b),
                "first_cut": firsts[c["peak"]],
                "cut_vs_peak": months_apart(pd.Timestamp(firsts[c["peak"]]), a),
                "spread_top": spread_day,
                "spread_top_level": win.max(),
                "low_vs_peak": months_apart(big["low"], a),
                "trough_vs_peak": (b.year - a.year) * 12 + b.month - a.month,
                "spread_vs_peak": months_apart(spread_day, a),
                "spread_vs_low_days": int((spread_day - big["low"]).days),
            }
        )
    stat = lambda x: {  # noqa: E731
        "n": len(x), "mean": x.mean(), "median": x.median(), "sd": x.std(),
        "ann_vol": x.std() * np.sqrt(12), "t": x.mean() / x.std() * np.sqrt(len(x)) if len(x) > 2 else None,
        "worst": x.min(), "worst_month": str(x.idxmin()), "best": x.max(), "down_share": float((x < 0).mean()),
    }  # fmt: skip
    out = {
        "recessions": rec,
        "in_recession": stat(mx[inrec]),
        "outside": stat(mx[~inrec]),
    }
    # CPI level, same month
    cpi = f["CPIAUCSL"]
    cpi.index = cpi.index.to_period("M")
    yoy = (cpi / cpi.shift(12) - 1).reindex(p)
    out["cpi"] = {
        "低于 2%": stat(mx[yoy < 0.02]),
        "2% 到 3%": stat(mx[(yoy >= 0.02) & (yoy < 0.03)]),
        "3% 及以上": stat(mx[yoy >= 0.03]),
    }
    hot = mx[yoy >= 0.03]
    out["cpi_hot_years"] = {
        int(k): int(v) for k, v in hot.groupby(hot.index.year).size().items()
    }
    out["cpi_missing"] = int(yoy.isna().sum())
    half = yoy.diff(6)
    out["cpi_direction"] = {"半年里升": stat(mx[half > 0]), "半年里降": stat(mx[half <= 0])}
    # Fed phase: the month belongs to a phase when its middle day lies inside
    mid = p.to_timestamp() + pd.Timedelta(days=14)
    ph = pd.Series("按兵不动", index=p)
    for name, spans in (("加息", HIKES), ("降息", CUTS)):
        for a, b in spans:
            ph[(mid >= pd.Timestamp(a)) & (mid <= pd.Timestamp(b))] = name
    out["fed"] = {k: stat(mx[ph == k]) for k in ("加息", "按兵不动", "降息")}
    out["fed_cut_each"] = {
        a[:7]: {**stat(mx[(mid >= pd.Timestamp(a)) & (mid <= pd.Timestamp(b))])}
        for a, b in CUTS
    }
    out["fed_hike_each"] = {
        a[:7]: {**stat(mx[(mid >= pd.Timestamp(a)) & (mid <= pd.Timestamp(b))])}
        for a, b in HIKES
    }
    dff = f["DFF"]
    out["fed_date_check_bp"] = {
        a: float(
            (
                dff[a:].head(10).median()
                - dff[: pd.Timestamp(a) - pd.Timedelta(days=1)].tail(10).median()
            )
            * 100
        )
        for spans in (HIKES, CUTS)
        for a, _ in spans
    }
    # same-month relation with changes
    end = lambda s: s.groupby(s.index.to_period("M")).last()  # noqa: E731
    ch = {
        "十年期国债收益率": end(f["DGS10"]).diff(),
        "十年期实际收益率": end(f["DFII10"]).diff(),
        "信用利差": end(f["BAA10Y"]).diff(),
    }
    out["same_month"] = {}
    for k, x in ch.items():
        both = pd.concat([m, x.reindex(m.index)], axis=1).dropna()
        both.columns = ["s", "x"]
        rows = {"from": str(both.index[0]), "all": both.s.corr(both.x), "n": len(both)}
        for lab, a, b in (("1993–1999", "1993-01", "1999-12"), ("2000–2009", "2000-01", "2009-12"),
                          ("2010–2019", "2010-01", "2019-12"), ("2020–2025", "2020-01", "2025-09")):  # fmt: skip
            z = both[(both.index >= a) & (both.index <= b)]
            rows[lab] = z.s.corr(z.x) if len(z) > 24 else None
        worst = both.s.nsmallest(int(round(len(both) / 10))).index
        rows["change_in_worst"] = both.x[worst].mean()
        rows["change_in_worst_median"] = both.x[worst].median()
        rows["rose_in_worst"] = float((both.x[worst] > 0).mean())
        rows["worst_n"] = len(worst)
        out["same_month"][k] = rows
    return out


DECADES = [("1993–1999", "1993-02-01", "1999-12-31"), ("2000–2009", "2000-01-01", "2009-12-31"),
           ("2010–2019", "2010-01-01", "2019-12-31"), ("2020–2025.9", "2020-01-01", "2025-09-30")]  # fmt: skip


def decades(d: dict) -> list:
    ex = (d["ret"] - d["cash"]).dropna()
    rows = []
    for name, a, b in [("全部", "1993-02-01", "2025-09-30"), *DECADES]:
        x = ex[a:b]
        raw = d["ret"][a:b]
        s = same_vol(x, x)
        w = (1 + raw).cumprod()
        rows.append({"name": name, **s, "raw_maxdd": float((w / w.cummax().clip(lower=1) - 1).min()),
                     "ann_return": float(w.iloc[-1] ** (252 / len(w)) - 1),
                     "cash": float((1 + d["cash"][a:b]).prod() ** (252 / len(w)) - 1),
                     "t": s["sharpe"] * np.sqrt(len(x) / 252),
                     "excess_mean": x.mean() * 252})  # fmt: skip
    return rows


def relations(d: dict) -> dict:
    s = monthly(d["ret"].dropna())
    usd = d["fred"]["DTWEXBGS"]
    usd = usd.groupby(usd.index.to_period("M")).last().pct_change()
    series = {k: monthly(x.pct_change().dropna()) for k, x in d["funds"].items()}
    for k, x in d["funds"].items():  # the first month is a part of a month
        series[k] = series[k].iloc[1:]
    series["USD"] = usd
    out = {}
    for k, x in series.items():
        both = pd.concat([s, x], axis=1).dropna()
        both.columns = ["s", "x"]
        n = int(round(len(both) / 10))
        w = both.nsmallest(n, "s")
        row = {"from": str(both.index[0]), "n": len(both), "corr": both.s.corr(both.x), "worst_n": n,
               "corr_worst": w.s.corr(w.x), "worst_mean": w.x.mean(), "worst_median": w.x.median(),
               "worst_up": float((w.x > 0).mean()), "stock_worst_mean": w.s.mean(),
               "vol": both.x.std() * np.sqrt(12)}  # fmt: skip
        for lab, a, b in DECADES:
            z = both[(both.index >= a[:7]) & (both.index <= b[:7])]
            row[lab] = z.s.corr(z.x) if len(z) >= 36 else None
        ww = w[w.index >= "2020-01"]
        no22 = ww[ww.index.year != 2022]  # how much of the later mean is the one year
        row["worst_2020s_without_2022"] = {
            "n": len(no22),
            "mean": no22.x.mean(),
            "up": int((no22.x > 0).sum()),
        }
        row["worst_2020s"] = {"n": len(ww), "mean": ww.x.mean() if len(ww) else None,
                              "median": ww.x.median(), "up_n": int((ww.x > 0).sum()),
                              "up": float((ww.x > 0).mean()) if len(ww) else None}  # fmt: skip
        ww = w[w.index < "2020-01"]
        row["worst_before"] = {
            "n": len(ww),
            "mean": ww.x.mean(),
            "up": float((ww.x > 0).mean()),
        }
        row["worst_list"] = {str(i): v for i, v in w.x.items()}
        out[k] = row
    return out


def example(d: dict, g: pd.DataFrame) -> dict:
    """Two worked examples: what 100 dollars of SPY did in three years, and five gauges worked through on one day."""
    f = pd.read_parquet(
        LAKE / "yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet",
        columns=["session_date", "close"],
    )
    close = pd.Series(
        f["close"].astype(float).to_numpy(), pd.DatetimeIndex(f["session_date"])
    ).sort_index()[START:CUT]
    spy, years = d["spy"], {}
    for y in (2008, 2022, 2024):
        a, b = close[:f"{y - 1}-12-31"].index[-1], close[:f"{y}-12-31"].index[-1]
        years[y] = {
            "price": close[b] / close[a] - 1,
            "total": spy[b] / spy[a] - 1,
            "dividends": spy[b] / spy[a] - close[b] / close[a],
            "bills": float((1 + d["cash"][a:b].iloc[1:]).prod() - 1),
        }
    day = pd.Timestamp("2020-02-28")  # one day, five gauges, nothing after it
    bills = (1 + d["cash"]).cumprod()
    v21 = annual_vol(d["ret"], 21)
    one = {
        "day": day,
        "below_high": spy[day] / spy[:day].tail(252).max() - 1,
        "stock_year": spy[day] / spy.shift(252)[day] - 1,
        "bills_year": bills[day] / bills.shift(252)[day] - 1,
        "vol21": v21[day],
        "vol21_limit": v21[:day].quantile(0.975),
        **{k: g.loc[day, k] for k in ("spike", "term", "drawdown", "trend", "rv_high")},
    }
    return {"years": years, "one_day": one}


def limits(d: dict) -> dict:
    """What "volatility very high" has meant: the 97.5th percentile of its own past, at three dates."""
    v = annual_vol(d["ret"], 21)
    lim = v.expanding(756).quantile(0.975)
    return {
        "limit": {
            x: float(lim[:x].iloc[-1])
            for x in ("2007-12-31", "2009-12-31", "2025-09-30")
        },
        "top_of_fall": {
            f["high"].strftime("%Y-%m"): float(
                v[f["high"] : f["low"] + pd.Timedelta(days=30)].max()
            )
            for f in falls(d["spy"])
        },
    }


# ------------------------------------------------------------------------------------------------------------- write
def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if x is None or x is pd.NaT:
        return None
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, pd.Timestamp):
        return str(x.date())
    return x


def save(name: str, obj) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(
        json.dumps(clean(obj), indent=1, ensure_ascii=False) + "\n"
    )
    print("wrote", name)


def main() -> None:
    d = load()
    g = gauges(d)
    fs = falls(d["spy"])
    save("switches", switches(d, g))
    save("agreement", agreement(g))
    save("falls", fs)
    save("timing", timing(d, g, fs))
    save("phases", phases(d, g, fs))
    save("dials", dials(d, fs))
    save("held", held(d, g))
    save("saved_agreement", saved_agreement(d, g))
    save("low_beta", low_beta())
    save("books", books(d))
    save("shape", shape(d))
    save("macro", macro(d, fs))
    save("decades", decades(d))
    save("relations", relations(d))
    save("example", example(d, g))
    save("limits", limits(d))


if __name__ == "__main__":
    main()
