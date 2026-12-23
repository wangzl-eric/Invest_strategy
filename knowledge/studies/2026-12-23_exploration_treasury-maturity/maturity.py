"""Numbers of the exploration "US Treasuries, how long to hold" (G279, 2026-12-23, exploration agent for the lead).

Panels as listed in ``exploration_plan.md`` (committed before this file existed). Description only: no return after a
signal, a yield level or a state is computed; no recorded screen is run again (its saved scores and features are read);
no exchange price is read. Every series is cut at 2025-09-30, Treasury yields start 1993-01 (the earlier years are
reserved).

Run: PYTHONPATH=. python knowledge/studies/2026-12-23_exploration_treasury-maturity/maturity.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_path
from knowledge.shared.eda import explore as ex
from knowledge.shared.eda.data import cutoff, load_etf_panel

HERE = Path(__file__).resolve().parent
OUT = HERE / "results.json"
START = pd.Timestamp("1993-01-01")  # RES-001: no Treasury yield of 1970-1992
LAST = pd.Period("2025-09", "M")
KNOTS = {"DTB3": 0.25, "DGS2": 2.0, "DGS5": 5.0, "DGS10": 10.0, "DGS30": 30.0}
TENORS = [2, 5, 10, 30]
FUNDS = ["SHY", "IEF", "TLT", "TIP"]
MATCH = {"SHY": 2, "IEF": 10, "TLT": 30}
STEP_MONTHS = [
    pd.Period("2002-02", "M"),
    pd.Period("2006-02", "M"),
]  # 30-year yield re-based
PERIODS = {
    "1993–2001": ("1993-01", "2001-12"),
    "2002–2009": ("2002-01", "2009-12"),
    "2010–2019": ("2010-01", "2019-12"),
    "2020–2025": ("2020-01", "2025-09"),
}
FALLS = {
    "1994": ("1993-10", "1994-12"),
    "2013": ("2012-12", "2013-12"),
    "2022": ("2021-12", "2022-12"),
}
# checked against the effective rate in the market study (2026-12-22_exploration_treasuries/exploration.py)
HIKES = [
    ("1994-02-04", "1995-02-01"),
    ("1999-06-30", "2000-05-16"),
    ("2004-06-30", "2006-06-29"),
    ("2015-12-16", "2018-12-19"),
    ("2022-03-16", "2023-07-26"),
]
CUTS = [
    ("1995-07-06", "1996-01-31"),
    ("1998-09-29", "1998-11-17"),
    ("2001-01-03", "2003-06-25"),
    ("2007-09-18", "2008-12-16"),
    ("2019-07-31", "2020-03-15"),
    ("2024-09-18", "2025-09-30"),
]


# ------------------------------------------------------------------------------------------------------------ readers
def _root() -> Path:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env().data_lake_root / "clean"


def fred(sid: str) -> pd.Series:
    """One FRED series on its own dates, from 1993 (CPI from 1992) to the cutoff."""
    p = _root() / "fred/macro/global/native" / f"series_id={sid}" / "part-000.parquet"
    d = pd.read_parquet(p)
    s = pd.Series(d["value"].to_numpy(), index=pd.DatetimeIndex(d["date"]), name=sid)
    first = pd.Timestamp("1992-01-01") if sid == "CPIAUCSL" else START
    return s.sort_index().loc[first : cutoff()].dropna()


def month_end(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).last().loc[:LAST]


def month_mean(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).mean().loc[:LAST]


def curve() -> pd.DataFrame:
    """The five curve points in percent, daily; the bill's discount rate turned into a bond yield."""
    c = pd.concat([fred(k) for k in KNOTS], axis=1).dropna()
    d = c["DTB3"] / 100
    c["DTB3"] = 100 * 365 * d / (360 - 91 * d)
    return c


def saved(run: str, name: str) -> pd.DataFrame:
    """A saved file of a recorded screen; read, never computed again."""
    base = shared_path("data/signal_runs") / run
    hit = sorted(base.glob(f"*/stages/{name}.parquet"))
    if len(hit) != 1:
        raise FileNotFoundError(f"{run}/{name}: {len(hit)} files")
    return pd.read_parquet(hit[0]).loc[: cutoff()]


# ------------------------------------------------------------------------------------------------------- computed bonds
def price(coupon: float, y: float, years: float, dt: float) -> float:
    """Value of a par bond (semi-annual ``coupon``, decimals) ``dt`` years after purchase, at yield ``y``."""
    t = np.arange(1, int(round(years * 2)) + 1) / 2 - dt
    g = 1 + y / 2
    return float((coupon / 2 * g ** (-2 * t)).sum() + g ** (-2 * t[-1]))


def bond_months(c: pd.DataFrame, dt: float = 1 / 12) -> dict:
    """Per tenor, per row of ``c`` (month ends): total return of the row, split into coupon, roll-down and the rest."""
    x = np.array(list(KNOTS.values()))
    v = c.to_numpy() / 100
    out = {}
    for m in TENORS:
        rows = []
        for i in range(1, len(c)):
            y0 = float(np.interp(m, x, v[i - 1]))
            rolled = float(np.interp(m - dt, x, v[i - 1]))
            now = float(np.interp(m - dt, x, v[i]))
            coupon = (1 + y0 / 2) ** (2 * dt) - 1
            still = price(y0, rolled, m, dt) - 1
            total = price(y0, now, m, dt) - 1
            cash = (1 + v[i - 1][0] / 2) ** (2 * dt) - 1
            rows.append(
                (total, coupon, still - coupon, total - still, cash, total - cash)
            )
        out[m] = pd.DataFrame(
            rows,
            index=c.index[1:],
            columns=["total", "coupon", "roll", "move", "cash", "excess"],
        )
    out[30].loc[out[30].index.isin(STEP_MONTHS)] = np.nan
    return out


# ------------------------------------------------------------------------------------------------------------- helpers
def to10(r: pd.DataFrame | pd.Series, per_year: int = 12):
    return r * (0.10 / (r.std() * np.sqrt(per_year)))


def drawdown(r: pd.Series) -> tuple:
    w = (1 + r.dropna()).cumprod()
    top = w.cummax().clip(lower=1.0)
    dd = w / top - 1
    low = dd.idxmin()
    return float(dd.min()), str(w.loc[:low].idxmax()), str(low)


def scorecard(ex_ret: pd.DataFrame, spy: pd.Series) -> dict:
    """Same-volatility reading per column: pay, Sharpe, deepest fall, mean in the worst tenth of stock months."""
    out = {}
    bad = spy.reindex(ex_ret.index)
    bad = bad[bad <= bad.quantile(0.10)].index
    for k in ex_ret:
        r = ex_ret[k].dropna()
        s = to10(r)
        dd, top, low = drawdown(s)
        b = s.reindex(bad).dropna()
        out[str(k)] = {
            "months": len(r),
            "excess_year": r.mean() * 12,
            "vol_year": r.std() * np.sqrt(12),
            "sharpe": r.mean() / r.std() * np.sqrt(12),
            "t": r.mean() / r.std() * np.sqrt(len(r)),
            "multiple": 0.10 / (r.std() * np.sqrt(12)),
            "max_drawdown_10": dd,
            "dd_from": top,
            "dd_to": low,
            "bad_stock_mean_10": b.mean(),
            "bad_stock_median_10": b.median(),
            "bad_stock_up": int((b > 0).sum()),
            "bad_stock_n": len(b),
        }
    return out


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray, pd.Index)):
        return [clean(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (pd.Period, pd.Timestamp)):
        return str(x)[:10]
    return x


def series(s: pd.Series) -> dict:
    s = s.dropna()
    return {"x": [str(i)[:10] for i in s.index], "y": list(s.to_numpy(dtype=float))}


# -------------------------------------------------------------------------------------------------------------- panels
class Data:
    """Everything loaded once."""

    def __init__(self):
        self.curve_daily = curve()
        me = self.curve_daily.groupby(self.curve_daily.index.to_period("M")).last()
        self.curve = me.loc[:LAST]
        self.bonds = bond_months(self.curve)
        self.excess = pd.DataFrame({m: b["excess"] for m, b in self.bonds.items()})
        self.panel = load_etf_panel(
            ["SHY", "IEF", "TLT", "TIP", "SPY", "GSG", "GLD"], start="1993-01-01"
        )["ret"]
        g = self.panel.index.to_period("M")
        r = (1 + self.panel).groupby(g).prod(min_count=15) - 1
        self.funds = r.loc[:LAST]
        # the first month of a fund is a part of a month: left out
        for k in self.funds:
            first = self.panel[k].first_valid_index().to_period("M")
            self.funds.loc[self.funds.index <= first, k] = np.nan
        cash = self.bonds[2]["cash"]
        self.fund_excess = self.funds.sub(cash, axis=0)
        cpi = fred("CPIAUCSL")
        cpi.index = cpi.index.to_period("M")
        self.cpi = (100 * (cpi / cpi.shift(12) - 1)).loc["1993-01":LAST]
        self.months = pd.period_range("1993-01", LAST, freq="M")
        self.rec = ex.recession_months(ex.nber_cycles(), self.months)

    def fed(self) -> pd.Series:
        """hike / cut / hold for each month, by the cycle dates (known only afterwards)."""
        out = pd.Series("hold", index=self.months)
        for tag, spans in (("hike", HIKES), ("cut", CUTS)):
            for a, b in spans:
                a, b = pd.Period(a[:7], "M"), pd.Period(b[:7], "M")
                out[(out.index >= a) & (out.index <= b)] = tag
        return out


def panel_split(d: Data) -> dict:
    out = {}
    for name, (a, b) in {"1993–2025": ("1993-01", "2025-09"), **PERIODS}.items():
        out[name] = {}
        for m, t in d.bonds.items():
            x = t.loc[a:b].dropna()
            out[name][m] = {
                "months": len(x),
                "coupon": (x["coupon"] - x["cash"]).mean() * 12,
                "roll": x["roll"].mean() * 12,
                "move": x["move"].mean() * 12,
                "excess": x["excess"].mean() * 12,
                "sharpe": x["excess"].mean() / x["excess"].std() * np.sqrt(12),
            }
    chk = {}
    for f, m in MATCH.items():
        j = pd.concat(
            [d.funds[f], d.bonds[m]["total"]], axis=1, keys=["f", "b"]
        ).dropna()
        chk[f] = {
            "months": len(j),
            "corr": j["f"].corr(j["b"]),
            "fund_year": j["f"].mean() * 12,
            "bond_year": j["b"].mean() * 12,
            "fund_vol": j["f"].std() * np.sqrt(12),
            "bond_vol": j["b"].std() * np.sqrt(12),
        }
    return {"parts": out, "check": chk}


def still_curve_year(row: dict) -> dict:
    """What one year would pay if the curve did not move, and how far yields may rise before that is gone.

    Arithmetic on one day's curve, no later data: coupon and roll-down above the bill, in percent, and the parallel
    rise of all yields (percentage points) that brings the year down to the bill."""
    x = np.array(list(KNOTS.values()))
    v = np.array([row[k] for k in KNOTS]) / 100
    cash = (1 + v[0] / 2) ** 2 - 1
    out = {}
    for m in TENORS:
        y0 = float(np.interp(m, x, v))
        y1 = float(np.interp(m - 1, x, v))
        coupon = (1 + y0 / 2) ** 2 - 1
        still = price(y0, y1, m, 1.0) - 1
        lo, hi = -0.2, 0.2
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if price(y0, y1 + mid, m, 1.0) - 1 > cash else (lo, mid)
        out[m] = {
            "yield": 100 * y0,
            "yield_one_shorter": 100 * y1,
            "coupon": 100 * (coupon - cash),
            "roll": 100 * (still - coupon),
            "cushion": 100 * lo,
        }
    return out


def panel_scorecards(d: Data) -> dict:
    spy = d.funds["SPY"]
    bonds = d.excess[d.excess.index >= pd.Period("1993-02", "M")]
    f = d.fund_excess[FUNDS].dropna()
    out = {
        "bonds": scorecard(bonds, spy),
        "funds": scorecard(f, spy),
        "funds_window": [str(f.index[0]), str(f.index[-1])],
        "bonds_in_funds_window": scorecard(bonds.reindex(f.index), spy),
        "by_period": {},
    }
    ten = to10(bonds.dropna())
    out["paired"] = {}
    for m in (5, 10, 30):
        z = ten[2] - ten[m]
        out["paired"][m] = {
            "diff_year": 100 * z.mean() * 12,
            "t": z.mean() / z.std() * np.sqrt(len(z)),
            "months": len(z),
        }
    z = ten[5] - ten[30]
    out["paired_5_30"] = {
        "diff_year": 100 * z.mean() * 12,
        "t": z.mean() / z.std() * np.sqrt(len(z)),
        "months": len(z),
    }
    for name, (a, b) in PERIODS.items():
        out["by_period"][name] = scorecard(bonds.loc[a:b], spy)
    out["spy"] = scorecard(d.fund_excess[["SPY"]].reindex(f.index), spy)["SPY"]
    return out


def panel_distribution(d: Data) -> dict:
    wk = d.panel.index.to_period("W-FRI")
    w = (1 + d.panel[FUNDS]).groupby(wk).prod(min_count=3) - 1
    bill = d.curve_daily["DTB3"].groupby(d.curve_daily.index.to_period("W-FRI")).last()
    w = w.sub((bill.shift(1) / 100 * 7 / 365).reindex(w.index), axis=0).dropna()
    m = d.fund_excess[FUNDS].dropna()
    out = {}
    for tag, r, n in (("week", w, 52), ("month", m, 12)):
        out[tag] = {"from": str(r.index[0])[:10], "to": str(r.index[-1])[-10:]}
        for k in FUNDS:
            z = to10(r[k], n)
            sd = z.std()
            e = z - z.mean()
            worst, best = z.nsmallest(3), z.nlargest(3)
            q = z.quantile(0.05)
            out[tag][k] = {
                "n": len(z),
                "values": list(100 * z),
                "mean": 100 * z.mean(),
                "sd": 100 * sd,
                "skew": z.skew(),
                "kurt": z.kurt(),
                "beyond3": int((e.abs() > 3 * sd).sum()),
                "beyond3_down": int((e < -3 * sd).sum()),
                "es5": -100 * z[z <= q].mean(),
                "gain5": 100 * z[z >= z.quantile(0.95)].mean(),
                "up": float((z > 0).mean()),
                "worst": [[str(i)[-10:], 100 * v] for i, v in worst.items()],
                "best": [[str(i)[-10:], 100 * v] for i, v in best.items()],
                "worst_raw": 100 * r[k].min(),
                "best_raw": 100 * r[k].max(),
            }
    return out


def states(d: Data) -> dict:
    c = d.cpi.reindex(d.months)
    chg = c - c.shift(3)
    fed = d.fed()
    return {
        "衰退": d.rec == 1,
        "没有衰退": d.rec == 0,
        "通胀低于 2%": c < 2,
        "通胀 2%–3%": (c >= 2) & (c <= 3),
        "通胀高于 3%": c > 3,
        "通胀在升": chg > 0,
        "通胀在降": chg < 0,
        "加息周期": fed == "hike",
        "降息周期": fed == "cut",
        "按兵不动": fed == "hold",
    }


def panel_macro(d: Data) -> dict:
    r = to10(d.excess)
    rows = {}
    for name, flag in states(d).items():
        idx = flag.index[flag.fillna(False).to_numpy(dtype=bool)]
        x = r.reindex(idx)
        row = {"months": len(x.dropna(how="all"))}
        for m in TENORS:
            v = x[m].dropna()
            row[m] = {
                "mean_year": 100 * v.mean() * 12,
                "median_month": 100 * v.median(),
                "t": v.mean() / v.std() * np.sqrt(len(v)),
                "up": float((v > 0).mean()),
            }
        rows[name] = row
    # the same table without single episodes, for the sentences that lean on it
    rec = {}
    for _, c in ex.nber_cycles().iterrows():
        if c["peak"] >= pd.Period("1993-01", "M"):
            x = r[(r.index > c["peak"]) & (r.index <= c["trough"])]
            rec[f"{c['peak']}–{c['trough']}"] = {m: 100 * x[m].sum() for m in TENORS}
    hi = r[(states(d)["通胀高于 3%"]).reindex(r.index).fillna(False)]
    by_year = {
        str(y): {"months": len(g), **{m: 100 * g[m].sum() for m in TENORS}}
        for y, g in hi.groupby(hi.index.year)
    }
    # which cycles make the hiking and cutting averages (sums of monthly returns at the same volatility)
    cycles = []
    big = pd.Series(
        False, index=r.index
    )  # the two easings that paid the short end most
    for tag, spans in (("加息", HIKES), ("降息", CUTS)):
        for a, b in spans:
            a, b = pd.Period(a[:7], "M"), pd.Period(b[:7], "M")
            x = r[(r.index >= a) & (r.index <= b)]
            cycles.append(
                {
                    "kind": tag,
                    "from": str(a),
                    "to": str(b),
                    "months": len(x),
                    **{m: 100 * x[m].sum() for m in TENORS},
                }
            )
            if str(a) in ("2001-01", "2007-09"):
                big |= (big.index >= a) & (big.index <= b)
    rest = d.excess[~big]
    two_easings = {
        "months": int(big.sum()),
        "share": {m: r.loc[big, m].sum() / r[m].sum() for m in TENORS},
        "sharpe_rest": {
            m: rest[m].mean() / rest[m].std() * np.sqrt(12) for m in TENORS
        },
    }
    # yields first, the Fed later (that side only)
    dff = month_mean(fred("DFF")).diff()
    lead = {}
    for sid in ("DGS2", "DGS10"):
        t = ex.lead_lag_corr(month_mean(fred(sid)).diff(), dff, range(0, 13))
        lead[sid] = {
            "lag": list(t["lag"]),
            "corr": list(t["corr"]),
            "n": list(t["n"]),
        }
    two = month_mean(fred("DGS2"))
    turns = []
    for tag, spans in (("加息", HIKES), ("降息", CUTS)):
        for a, _ in spans:
            m0 = pd.Period(a[:7], "M")
            w = two[(two.index >= m0 - 24) & (two.index <= m0)]
            hit = w.idxmin() if tag == "加息" else w.idxmax()
            turns.append(
                {
                    "kind": tag,
                    "first_move": a,
                    "extreme": str(hit),
                    "level": w[hit],
                    "at_move": w[m0],
                    "months": (m0 - hit).n,
                    "window_months": len(w) - 1,
                }
            )
    ten = month_mean(fred("DGS10"))
    real = (ten - d.cpi).dropna()
    tips = month_mean(fred("DFII10"))
    j = pd.concat([ten, d.cpi], axis=1, keys=["y", "c"]).dropna()
    return {
        "states": rows,
        "recessions": rec,
        "high_inflation_by_year": by_year,
        "cycles": sorted(cycles, key=lambda c: c["from"]),
        "two_easings": two_easings,
        "lead": lead,
        "turns": sorted(turns, key=lambda t: t["first_move"]),
        "real": {
            "after_cpi": series(real),
            "tips": series(tips),
            "negative_months": int((real < 0).sum()),
            "months": len(real),
            "low": [str(real.idxmin()), real.min(), tips[real.idxmin()]],
            "high": [str(real.idxmax()), real.max()],
            "last": [str(real.index[-1]), real.iloc[-1], tips.iloc[-1]],
            "corr_level": j["y"].corr(j["c"]),
            "corr_level_to_2019": j.loc[:"2019-12", "y"].corr(j.loc[:"2019-12", "c"]),
            "corr_level_from_2020": j.loc["2020-01":, "y"].corr(j.loc["2020-01":, "c"]),
        },
    }


def panel_years(d: Data) -> dict:
    """Per year: the correlation of weekly stock returns and weekly moves of the 10-year yield (sign turned)."""
    wk = d.panel.index.to_period("W-FRI")
    spy = (1 + d.panel["SPY"]).groupby(wk).prod(min_count=3) - 1
    ten = d.curve_daily["DGS10"].groupby(d.curve_daily.index.to_period("W-FRI")).last()
    j = pd.concat([spy, -ten.diff()], axis=1, keys=["s", "b"]).dropna()
    j = j[j.index.end_time >= pd.Timestamp("1993-02-05")]
    rows = []
    for y, g in j.groupby(j.index.end_time.year):
        c = d.cpi[d.cpi.index.year == y]
        rows.append(
            {"year": int(y), "corr": g["s"].corr(g["b"]), "cpi": c.mean(), "n": len(g)}
        )
    t = pd.DataFrame(rows)
    core = t[~t["year"].isin([2021, 2022, 2023])]
    late = t[t["year"] >= 1998]
    return {
        "rows": rows,
        "corr_all": t["corr"].corr(t["cpi"]),
        "corr_without_2021_23": core["corr"].corr(core["cpi"]),
        "corr_from_1998": late["corr"].corr(late["cpi"]),
        "positive_years": [int(v) for v in t.loc[t["corr"] > 0, "year"]],
    }


def panel_others(d: Data) -> dict:
    """Same-month correlation with other things, in all months and in the worst tenth of stock months."""
    others = pd.DataFrame(
        {
            "SPY": d.funds["SPY"],
            "dollar": 100 * month_end(fred("DTWEXBGS")).pct_change(fill_method=None),
            "GSG": d.funds["GSG"],
            "GLD": d.funds["GLD"],
            "credit": month_end(fred("BAA10Y")).diff(),
        }
    )
    j = pd.concat([d.fund_excess[FUNDS], others], axis=1).dropna()
    bad = j[j["SPY"] <= j["SPY"].quantile(0.10)]
    good = {"all": j, "bad": bad}
    out = {"from": str(j.index[0]), "to": str(j.index[-1]), "n": len(j)}
    out["n_bad"] = len(bad)
    for tag, x in good.items():
        out[tag] = {
            f: {o: x[f].corr(x[o]) for o in others.columns if o != "SPY" or tag}
            for f in FUNDS
        }
    s = to10(j[FUNDS])
    out["bad_months"] = [
        {
            "month": str(m),
            "SPY": 100 * j.loc[m, "SPY"],
            **{f: 100 * s.loc[m, f] for f in FUNDS},
        }
        for m in bad.index
    ]
    return out


def direction_frame(d: Data) -> pd.DataFrame:
    """Four daily readings, + = hold long bonds: carry (049), policy stand-in (050), supply (005), trend."""
    carry = saved("duration_carry_ts_idea049", "03_scores/scores")["IEF"]
    sup = saved("issuance_mix_xs_idea005", "03_scores/scores")
    tr = (1 + d.panel["IEF"].dropna()).cumprod()
    trend = 100 * (tr.shift(21) / tr.shift(252) - 1)
    # both rates of day t are published on the next session: known one session later
    policy = (fred("DFF") - fred("DGS2")).dropna()
    policy = policy.reindex(tr.index, method="ffill").shift(1)
    return pd.DataFrame(
        {
            "carry": carry,
            "policy": policy,
            "supply": sup["TLT"] - sup["SHY"],
            "trend": trend,
        }
    ).reindex(tr.index)


def panel_signals(d: Data) -> dict:
    f = direction_frame(d)
    names = list(f.columns)
    ends = f.groupby(f.index.to_period("M")).tail(1)
    ends = ends.loc["2003-01-01":"2025-04-28"]
    out = {"lines": {k: series(ends[k]) for k in names}, "own": {}, "agree": {}}
    for k in names:
        s, day = ends[k].dropna(), f[k].dropna()
        up = s > 0
        turns = int((up != up.shift()).sum() - 1)
        run = (up != up.shift()).cumsum()
        spans = up.groupby(run).agg(["first", "size"])
        longest = spans.loc[~spans["first"], "size"]
        out["own"][k] = {
            "from": str(s.index[0])[:10],
            "to": str(s.index[-1])[:10],
            "month_ends": len(s),
            "long_share": float(up.mean()),
            "long_share_all_days": float((day > 0).mean()),
            "turns": turns,
            "longest_short": int(longest.max()) if len(longest) else 0,
            "median": s.median(),
            "low": [str(s.idxmin())[:7], s.min()],
            "high": [str(s.idxmax())[:7], s.max()],
            "short_spells": [
                [str(g.index[0])[:7], str(g.index[-1])[:7], len(g)]
                for _, g in s[~up].groupby(run[~up])
            ],
        }
    j = (ends.dropna() > 0).astype(int)
    jd = f.loc["2003-01-01":"2025-04-28"].dropna()
    jd = (jd > 0).astype(int)
    out["window"] = [str(j.index[0])[:7], str(j.index[-1])[:7], len(j)]
    out["n_days"] = len(jd)
    for a in names:
        out["agree"][a] = {
            b: {
                "same": float((j[a] == j[b]).mean()),
                "same_days": float((jd[a] == jd[b]).mean()),
                "chance": float(
                    j[a].mean() * j[b].mean() + (1 - j[a].mean()) * (1 - j[b].mean())
                ),
            }
            for b in names
        }
    votes = j.sum(axis=1)
    out["votes"] = {int(k): int((votes == k).sum()) for k in range(5)}
    cards = j[["carry", "policy", "supply"]].sum(axis=1)
    out["cards_same"] = int(cards.isin([0, 3]).sum())
    out["cards_all_long"] = int((cards == 3).sum())
    out["cards_all_short"] = [str(i)[:7] for i in cards.index[cards == 0]]
    # what each score is made of
    car = saved("duration_carry_ts_idea049", "02_features/carry")
    rol = saved("duration_carry_ts_idea049", "02_features/rolldown")
    sco = saved("duration_carry_ts_idea049", "03_scores/scores")
    five = ["SHY", "IEI", "IEF", "TLT", "ZROZ"]
    g = sco.index.to_period("M")
    e = sco.groupby(g).tail(1).index
    out["carry_made_of"] = {
        k: {
            "carry": car.loc[e, k].where(sco.loc[e, k].notna()).mean(),
            "roll": rol.loc[e, k].where(sco.loc[e, k].notna()).mean(),
            "score": sco.loc[e, k].mean(),
        }
        for k in five
    }
    full = sco.loc[e, five].dropna()
    out["carry_top"] = {
        "months": len(full),
        "top": {
            k: int(v) for k, v in full.idxmax(axis=1).value_counts().reindex(five, fill_value=0).items()
        },  # fmt: skip
    }
    s5 = saved("issuance_mix_xs_idea005", "03_scores/scores").dropna()
    e5 = s5.groupby(s5.index.to_period("M")).tail(1)
    out["supply_weakest"] = {
        "months": len(e5),
        "weakest": {k: int(v) for k, v in e5.idxmin(axis=1).value_counts().items()},
        "changes": int((e5.idxmin(axis=1) != e5.idxmin(axis=1).shift()).sum() - 1),
    }
    sup = saved("issuance_mix_xs_idea005", "02_features/supply") / 1e9
    fed = saved("issuance_mix_xs_idea005", "02_features/fed_change") / 1e9
    share = saved("issuance_mix_xs_idea005", "02_features/private_share")
    out["supply_examples"] = {}
    for day in ("2008-12-31", "2021-06-30", "2024-12-31"):
        out["supply_examples"][day] = {
            k: {
                "supply": sup.loc[day, k],
                "fed": fed.loc[day, k],
                "share": share.loc[day, k],
                "score": s5.loc[day, k],
            }
            for k in ("SHY", "IEF", "TLT")
        }
    ex_day = pd.Timestamp("2025-03-31")
    out["example"] = {
        "day": "2025-03-31",
        **{
            k: {
                "carry": car.loc[ex_day, k],
                "roll": rol.loc[ex_day, k],
                "score": sco.loc[ex_day, k],
            }
            for k in ("SHY", "IEF", "TLT")
        },
        "curve": dict(
            saved("duration_carry_ts_idea049", "02_features/curve").loc[ex_day]
        ),
    }
    return out


def panel_curves(d: Data) -> dict:
    out = {}
    for day in ("2003-06-30", "2006-12-29", "2010-12-31", "2023-06-30", "2025-09-30"):
        row = dict(d.curve_daily.loc[day])
        out[day] = {"curve": row, "still": still_curve_year(row)}
    return out


def panel_falls(d: Data) -> dict:
    out = {}
    ten = d.curve["DGS10"]
    for name, (a, b) in FALLS.items():
        w = ten.loc[a:b]
        low = min(
            (m for m in w.index),
            key=lambda m: w[m] - w.loc[m:].max(),
        )
        high = w.loc[low:].idxmax()
        row = {"from": str(low), "to": str(high), "months": (high - low).n}
        row["rise"] = {k: d.curve.loc[high, k] - d.curve.loc[low, k] for k in KNOTS}
        row["bonds"] = {}
        for m, t in d.bonds.items():
            x = t[(t.index > low) & (t.index <= high)]
            total = float((1 + x["total"]).prod() - 1)
            row["bonds"][m] = {
                "total": 100 * total,
                "coupon": 100 * x["coupon"].sum(),
                "price": 100 * (total - x["coupon"].sum()),
                "cash": 100 * x["cash"].sum(),
            }
        z = to10(d.excess)
        z = z[(z.index > low) & (z.index <= high)]
        row["same_vol"] = {m: 100 * float((1 + z[m]).prod() - 1) for m in TENORS}
        g = d.funds.loc[low + 1 : high]
        row["funds"] = {
            k: 100 * float((1 + g[k]).prod() - 1)
            for k in ("SHY", "IEF", "TLT", "TIP", "SPY")
            if g[k].notna().all()
        }
        row["cpi"] = [d.cpi[low], d.cpi[high]]
        out[name] = row
    return out


def main() -> None:
    d = Data()
    res = {
        "split": panel_split(d),
        "scorecards": panel_scorecards(d),
        "distribution": panel_distribution(d),
        "macro": panel_macro(d),
        "years": panel_years(d),
        "others": panel_others(d),
        "signals": panel_signals(d),
        "curves": panel_curves(d),
        "falls": panel_falls(d),
    }
    OUT.write_text(json.dumps(clean(res), ensure_ascii=False, indent=1) + "\n")
    print("wrote", OUT.name, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
