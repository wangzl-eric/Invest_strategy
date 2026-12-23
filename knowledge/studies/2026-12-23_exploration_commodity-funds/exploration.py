"""Commodity funds, the numbers of the exploration page (G279, 2026-12-23): results/numbers.json and results/charts.json.

The panels are those of ``exploration_plan.md``, committed before this file was run. Description only: same-day, same-month
and same-year facts. No return is sorted by a state of the curve, by a calendar month or by an earlier macro reading. Data
stop at 2025-09-30. The energy contracts are the EIA's publication (1993-01 to 2024-04-05); no CME, ICE or pysystemtrade
file is read. The nearest contract stands in for the price: the lake has no spot series.

Run (repo root): python knowledge/studies/2026-12-23_exploration_commodity-funds/exploration.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as ex
from knowledge.shared.eda.data import cutoff, load_cash, load_etf_panel

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
FUNDS = ["USO", "UNG", "USL", "BNO", "DBO", "GSG", "DBA", "CORN", "WEAT", "SOYB", "CPER", "GLD", "SLV", "PPLT", "PALL"]  # fmt: skip
CORE = [
    "USO",
    "UNG",
    "GSG",
    "DBA",
    "GLD",
    "SLV",
]  # the main comparison, with SPY and IEF
OTHERS = ["SPY", "IEF"]
FIRST = pd.Timestamp("1993-01-01")  # RES-001 holds crude and heating oil of 1970-1992
EIA_LAST = pd.Timestamp("2024-04-05")  # the source stopped
LAST = pd.Period("2025-09", "M")
SPRING_2020 = pd.period_range("2020-02", "2020-05", freq="M")
FULL_YEARS = {"USO": ("CL", 2007, 2023), "UNG": ("NG", 2008, 2023)}
PERIODS = {
    "2007-2013": ("2007-05", "2013-12"),
    "2014-2019": ("2014-01", "2019-12"),
    "2020-2025": ("2020-01", "2025-09"),
}
# first and last move of each cycle, as the Treasury exploration checked them against the effective rate
FED = {
    "降息 2007-09 到 2008-12": ("2007-09-18", "2008-12-16"),
    "加息 2015-12 到 2018-12": ("2015-12-16", "2018-12-19"),
    "降息 2019-07 到 2020-03": ("2019-07-31", "2020-03-15"),
    "加息 2022-03 到 2023-07": ("2022-03-16", "2023-07-26"),
}


# ------------------------------------------------------------------------------------------------------------ readers
def _lake() -> Path:
    from alpha_research.quant_data.qconfig import QuantDataSettings

    return QuantDataSettings.from_env().data_lake_root / "clean"


def fred(sid: str) -> pd.Series:
    """One series on the days it is about (description, not a signal)."""
    d = pd.read_parquet(_lake() / f"fred/macro/global/native/series_id={sid}/part-000.parquet", columns=["date", "value"])  # fmt: skip
    s = pd.Series(d["value"].astype(float).to_numpy(), index=pd.to_datetime(d["date"]))
    return s.sort_index().loc[FIRST : cutoff()].dropna().rename(sid)


def eia(product: str) -> pd.DataFrame:
    """Settlement of contracts 1 to 4, session by contract, 1993-01 to 2024-04-05."""
    d = pd.read_parquet(_lake() / f"eia/futures_chain/nymex_energy_nearby/1d/product={product}/part-000.parquet", columns=["date", "contract", "settle"])  # fmt: skip
    d["date"] = pd.to_datetime(d["date"])
    d = d[(d["date"] >= FIRST) & (d["date"] <= EIA_LAST)]
    return d.pivot(index="date", columns="contract", values="settle").sort_index()


def joined(ret: pd.DataFrame, volume: pd.DataFrame) -> pd.DataFrame:
    """A session without volume has no real price: its return is joined to the next traded session."""
    out = {}
    for c in ret:
        r, v = ret[c].dropna(), volume[c].reindex(ret[c].dropna().index)
        traded = v.fillna(0) > 0
        group = traded[::-1].cumsum()[
            ::-1
        ]  # an untraded day shares the next traded day
        whole = (1 + r).groupby(group).prod() - 1
        s = pd.Series(np.nan, index=r.index)
        s[traded] = whole.reindex(group[traded]).to_numpy()
        out[c] = s
    return pd.DataFrame(out).reindex(ret.index)


def to_months(r: pd.DataFrame) -> pd.DataFrame:
    """Calendar-month returns; the first, partial month of a fund is dropped."""
    m = (1 + r).groupby(r.index.to_period("M")).prod(min_count=1) - 1
    for c in m:
        first = r[c].first_valid_index()
        if first is not None and first.day > 5:
            m.loc[: first.to_period("M"), c] = np.nan
    return m.loc[:LAST]


def month_last(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).last()


def month_mean(s: pd.Series) -> pd.Series:
    return s.groupby(s.index.to_period("M")).mean()


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, pd.Timestamp):
        return str(x.date())
    if isinstance(x, pd.Period):
        return str(x)
    return None if x is pd.NaT else x


class Data:
    def __init__(self):
        p = load_etf_panel(FUNDS + OTHERS, start="2004-11-01")
        self.raw = p["ret"]
        self.no_volume = {c: int(((p["volume"][c].fillna(0) <= 0) & p["ret"][c].notna()).sum()) for c in p["ret"]}  # fmt: skip
        self.day = joined(p["ret"], p["volume"])
        self.month = to_months(self.day)
        self.cash_day = load_cash(self.day.index)
        self.cash = (1 + self.cash_day).groupby(self.cash_day.index.to_period("M")).prod() - 1  # fmt: skip
        self.cash = self.cash.loc[:LAST]
        self.curve = {k: eia(k) for k in ("CL", "NG", "RB")}


def growth(r) -> float:
    r = pd.Series(r).dropna()
    return float((1 + r).prod() - 1) if len(r) else float("nan")


def max_fall(r: pd.Series) -> float:
    w = (1 + r.dropna()).cumprod()
    return float((w / w.cummax().clip(lower=1.0) - 1).min())


# ------------------------------------------------------------------------------------------------------------- panels
def products(d: Data) -> dict:
    out = {}
    for t in FUNDS + OTHERS:
        r = d.day[t].dropna()
        ep = ex.drawdown_table(r, 1).iloc[0]
        y = len(d.month[t].dropna()) / 12
        out[t] = {
            "first": r.index[0],
            "years": y,
            "per_year": (1 + growth(d.month[t])) ** (1 / y) - 1,
            "vol": r.std() * np.sqrt(252),
            "fall": ep["depth"],
            "fall_from": ep["peak"],
            "fall_to": ep["trough"],
            "won_back": ep["recovery"],
            "total": growth(d.month[t]),
            "no_volume_days": d.no_volume[t],
        }
    return out


def lag_by_year(d: Data) -> dict:
    """Fund, nearest contract and bills per calendar year; the log gap; the year's mean distance contract 1 to 2."""
    out = {}
    for t, (root, y0, y1) in FULL_YEARS.items():
        c = d.curve[root]
        end = month_last(c[1])
        near = c[(c[1] > 0) & (c[2] > 0)]
        slope = np.log(near[1] / near[2])
        rows = []
        for y in range(y0, y1 + 1):
            m = pd.period_range(f"{y}-01", f"{y}-12", freq="M")
            fund, bills = growth(d.month[t].reindex(m)), growth(d.cash.reindex(m))
            price = float(end[pd.Period(f"{y}-12", "M")] / end[pd.Period(f"{y - 1}-12", "M")] - 1)  # fmt: skip
            rows.append(
                {
                    "year": y,
                    "months": int(d.month[t].reindex(m).notna().sum()),
                    "fund": fund,
                    "price": price,
                    "bills": bills,
                    "gap": np.log1p(fund) - np.log1p(price) - np.log1p(bills),
                    "slope": float(slope[slope.index.year == y].mean() * 12),
                }
            )
        f = pd.DataFrame(rows)
        n = len(f)
        worst = f.nsmallest(3, "gap")
        out[t] = {
            "rows": rows,
            "first_price": float(end[pd.Period(f"{y0 - 1}-12", "M")]),
            "last_price": float(end[pd.Period(f"{y1}-12", "M")]),
            "fund_total": growth(f["fund"]),
            "price_total": growth(f["price"]),
            "bills_total": growth(f["bills"]),
            "gap_mean": f["gap"].mean(),
            "gap_median": f["gap"].median(),
            "gap_per_year_simple": np.expm1(f["gap"].mean()),
            "years_behind": int((f["gap"] < 0).sum()),
            "years": n,
            "worst_years": worst["year"].tolist(),
            "worst_share": worst["gap"].sum() / f["gap"].sum(),
            "gap_mean_without_worst": f.drop(worst.index)["gap"].mean(),
            "corr_gap_slope": f["gap"].corr(f["slope"]),
            "corr_without_2020": f[f["year"] != 2020]["gap"].corr(f[f["year"] != 2020]["slope"]),
            "slope_mean": f["slope"].mean(),
            "price_up_fund_down": f[(f["price"] > 0) & (f["fund"] < 0)]["year"].tolist(),
        }  # fmt: skip
    return out


def equal_vol(d: Data, names: list, start: str) -> dict:
    """Above cash at 10% volatility a year over the whole window: Sharpe, deepest fall, mean in SPY's worst tenth of months."""
    x = d.day.loc[start:, names].sub(d.cash_day.loc[start:], axis=0)
    x = x * 0.10 / (x.std() * np.sqrt(252))
    m = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    spy = d.month["SPY"].loc[start:]
    bad = spy[spy <= spy.quantile(0.10)].index
    return {t: {"sharpe": x[t].mean() / x[t].std() * np.sqrt(252), "per_year": x[t].mean() * 252, "fall": max_fall(x[t]), "bad_mean": m.loc[bad, t].mean(), "n_bad": len(bad)} for t in names}  # fmt: skip


def same_oil(d: Data) -> dict:
    out = {"equal_vol": equal_vol(d, ["USO", "USL", "DBO", "BNO"], "2010-07-01")}
    windows = {
        "2008-01": ["USO", "USL", "DBO"],
        "2010-07": ["USO", "USL", "DBO", "BNO"],
    }
    for start, names in windows.items():
        m = d.month.loc[start:, names]
        assert m.notna().all().all()
        y = m.groupby(m.index.year).apply(lambda g: (1 + g).prod() - 1)
        without = m[m.index.year != 2020]
        three = m[
            ~m.index.year.isin([2009, 2016, 2020])
        ]  # the years USO fell behind most
        out[start] = {
            "months": len(m),
            "total": {t: growth(m[t]) for t in names},
            "per_year": {t: (1 + growth(m[t])) ** (12 / len(m)) - 1 for t in names},
            "per_year_without_2020": {t: (1 + growth(without[t])) ** (12 / len(without)) - 1 for t in names},
            "per_year_without_three": {t: (1 + growth(three[t])) ** (12 / len(three)) - 1 for t in names},
            "vol": {t: m[t].std() * np.sqrt(12) for t in names},
            "years": {t: {int(k): v for k, v in y[t].items()} for t in names},
        }  # fmt: skip
    return out


def one_roll(d: Data, root: str, year: int) -> dict:
    """Old and next contract with real prices on the 14th (or the session before) of each month of ``year``."""
    c = d.curve[root]
    rows = []
    for m in range(1, 13):
        s = c[(c.index.year == year) & (c.index.month == m) & (c.index.day <= 14)]
        rows.append({"day": s.index[-1], "c1": s[1].iloc[-1], "c2": s[2].iloc[-1]})
    return {"year": year, "rows": rows}


def distribution(d: Data) -> dict:
    names = ["USO", "UNG", "GSG", "DBA", "GLD", "SLV", "CPER", "SPY"]
    r = d.day[names]
    s = ex.distribution_summary(r)
    out = {}
    for t in names:
        x = r[t].dropna()
        z = (x - x.mean()) / x.std()
        quiet = x[~x.index.to_period("M").isin(SPRING_2020)]
        best = x.sort_values(ascending=False).head(5)
        m = d.month[t].dropna()
        q = m.quantile(0.10)
        out[t] = {
            "n": len(x),
            "sd": s.loc[t, "sd"],
            "skew": s.loc[t, "skew"],
            "kurt": s.loc[t, "excess_kurtosis"],
            "kurt_without_spring_2020": quiet.kurt(),
            "skew_without_spring_2020": quiet.skew(),
            "beyond3": int((z.abs() > 3).sum()),
            "beyond3_normal": 0.0027 * len(x),
            "below3": int((z < -3).sum()),
            "above3": int((z > 3).sum()),
            "worst": [[k, v] for k, v in x.sort_values().head(5).items()],
            "best": [[k, v] for k, v in best.items()],
            "worst_tenth_months": m[m <= q].mean(),
            "best_tenth_months": m[m >= m.quantile(0.90)].mean(),
            "month_skew": m.skew(),
            "month_kurt": m.kurt(),
            "worst_month": [m.idxmin(), m.min()],
            "best_month": [m.idxmax(), m.max()],
        }
    return out


def spring_2020(d: Data) -> dict:
    c = d.curve["CL"]
    days = ["2019-12-31", "2020-02-20", "2020-03-31", "2020-04-17", "2020-04-20", "2020-04-21", "2020-04-28", "2020-06-30", "2020-12-31", "2021-12-31"]  # fmt: skip
    prices = {x: {k: float(c.loc[x, k]) for k in (1, 2, 3, 4)} for x in days}
    base = pd.Timestamp("2019-12-31")
    rows = []
    for x in days[1:]:
        t = pd.Timestamp(x)
        rows.append(
            {
                "day": x,
                "price": float(c.loc[t, 1] / c.loc[base, 1] - 1),
                **{f: growth(d.day.loc[base + pd.Timedelta(days=1) : t, f]) for f in ("USO", "USL", "BNO")},
            }
        )  # fmt: skip
    from_low = growth(d.day.loc["2020-04-29":"2020-12-31", "USO"])
    return {
        "prices": prices,
        "since_2019": rows,
        "april": {t: float(d.month.loc["2020-04", t]) for t in ("USO", "USL", "BNO", "DBO", "GSG", "UNG", "GLD", "SPY")},
        "april_20_21": {t: [float(d.day.loc[x, t]) for x in ("2020-04-20", "2020-04-21")] for t in ("USO", "USL", "BNO")},
        "uso_from_2020_04_28_to_year_end": from_low,
        "price_from_2020_04_28_to_year_end": float(c.loc["2020-12-31", 1] / c.loc["2020-04-28", 1] - 1),
    }  # fmt: skip


def macro(d: Data) -> dict:
    cpi = month_last(fred("CPIAUCSL"))
    infl = (cpi / cpi.shift(12) - 1).loc[:LAST] * 100
    names = CORE + OTHERS
    m = d.month[names].loc["2007-05":]
    twelve = np.expm1(np.log1p(m).rolling(12).sum())
    out: dict = {"inflation": {}, "bands": {}, "same_month": {}}
    for t in names:
        x = pd.concat([twelve[t], infl], axis=1, keys=["r", "i"]).dropna()
        yr = x[x.index.month == 12]
        calm = x[(x.index < pd.Period("2021-01", "M"))]
        out["inflation"][t] = {
            "corr": x["r"].corr(x["i"]),
            "n": len(x),
            "corr_to_2020": calm["r"].corr(calm["i"]),
            "corr_calendar_years": yr["r"].corr(yr["i"]),
            "n_years": len(yr),
        }
    above = m.sub(d.cash.loc["2007-05":], axis=0)
    daily = d.day.loc["2007-05":, m.columns].sub(d.cash_day.loc["2007-05":], axis=0)
    above = (
        above * 0.10 / (daily.std() * np.sqrt(252))
    )  # the same 10% a year for every fund, as in periods()
    band = pd.cut(
        infl, [-10, 2, 4, 20], labels=["低于 2%", "2% 到 4%", "高于 4%"], right=False
    )
    for t in names:
        x = pd.concat([above[t], band], axis=1, keys=["r", "b"]).dropna()
        out["bands"][t] = {}
        for k, g in x.groupby("b", observed=True):
            out["bands"][t][str(k)] = {"n": len(g), "mean": g["r"].mean() * 12, "median": g["r"].median() * 12, "up": float((g["r"] > 0).mean())}  # fmt: skip
    hi = band[(band == "高于 4%") & (band.index >= pd.Period("2007-05", "M"))].index
    out["high_inflation_months"] = [str(x) for x in hi]
    # same month: dollar, real yield, credit spread
    dollar = np.log(month_last(fred("DTWEXBGS"))).diff()
    real = month_last(fred("DFII10")).diff()
    spread = month_last(fred("BAA10Y")).diff()
    infl_exp = month_last(fred("T10YIE")).diff()
    for label, s in (("dollar", dollar), ("real_yield", real), ("credit", spread), ("breakeven", infl_exp)):  # fmt: skip
        out["same_month"][label] = {}
        for t in names:
            x = pd.concat([m[t], s], axis=1, keys=["r", "s"]).dropna()
            y = x[~x.index.isin(SPRING_2020)]
            early, late = x.loc[:"2021-12"], x.loc["2022-01":]
            out["same_month"][label][t] = {
                "corr": x["r"].corr(x["s"]),
                "without_spring_2020": y["r"].corr(y["s"]),
                "to_2021": early["r"].corr(early["s"]),
                "from_2022": late["r"].corr(late["s"]),
                "n": len(x),
            }
    gold = pd.concat([m["GLD"], real], axis=1, keys=["r", "s"]).dropna()
    for label, g in (("to_2021", gold.loc[:"2021-12"]), ("from_2022", gold.loc["2022-01":])):  # fmt: skip
        fit = ex.ols_nw(g["r"], g[["s"]], 3)
        out.setdefault("gold_real_yield", {})[label] = {"slope": fit["coef"]["s"], "t": fit["t"]["s"], "n": fit["n"], "gold": growth(g["r"]), "real_yield_change": g["s"].sum()}  # fmt: skip
    # price of energy and CPI: price first, nought to three months
    dc = np.log(cpi).diff() * 100
    out["cpi_lag"] = {}
    for root in ("CL", "RB"):
        p = np.log(month_mean(d.curve[root][1])).diff() * 100
        p = p.loc[:"2024-03"]
        out["cpi_lag"][root] = []
        for k in range(0, 4):
            x = pd.concat([p, dc.shift(-k)], axis=1, keys=["p", "c"]).dropna()
            x = x[x.index >= pd.Period("2006-01", "M")]
            y = x[~x.index.isin(SPRING_2020)]
            out["cpi_lag"][root].append({"lag": k, "corr": x["p"].corr(x["c"]), "without_spring_2020": y["p"].corr(y["c"]), "n": len(x)})  # fmt: skip
        both = pd.concat([p, dc, dc.shift(-1)], axis=1, keys=["p", "c0", "c1"]).dropna()
        fit0, fit1 = ex.ols_nw(both["c0"], both[["p"]], 3), ex.ols_nw(both["c1"], both[["p"]], 3)  # fmt: skip
        out["cpi_lag"][root + "_slopes"] = {"same": fit0["coef"]["p"], "same_t": fit0["t"]["p"], "next": fit1["coef"]["p"], "next_t": fit1["t"]["p"], "n": fit0["n"]}  # fmt: skip
    out["cpi_yoy_monthly"] = {
        str(k): v for k, v in infl.loc["2007-05":].items() if v == v
    }
    out["gsg_12m"] = {str(k): v * 100 for k, v in twelve["GSG"].dropna().items()}
    out["gld_12m"] = {str(k): v * 100 for k, v in twelve["GLD"].dropna().items()}
    return out


def recessions(d: Data) -> dict:
    cl = month_mean(d.curve["CL"][1])
    out = {"funds": {}, "oil_peak": []}
    cyc = ex.nber_cycles()
    cyc = cyc[cyc["peak"] >= pd.Period("2001-01", "M")]
    for _, c in cyc.iterrows():
        months = pd.period_range(c["peak"] + 1, c["trough"], freq="M")
        name = f"{c['peak'] + 1} 到 {c['trough']}"
        if c["peak"] >= pd.Period("2007-06", "M"):
            out["funds"][name] = {t: growth(d.month[t].reindex(months)) for t in CORE + OTHERS}  # fmt: skip
            parts = {"before": pd.period_range(c["peak"] + 1, "2008-06", freq="M"), "after": pd.period_range("2008-07", c["trough"], freq="M")}  # fmt: skip
            if c["peak"].year == 2007:
                out["split_2008"] = {k: {t: growth(d.month[t].reindex(v)) for t in CORE + OTHERS} for k, v in parts.items()}  # fmt: skip
        w = cl.loc[c["peak"] - 12 : c["trough"]]
        top, low = w.idxmax(), cl.loc[w.idxmax() : c["trough"] + 6].idxmin()
        out["oil_peak"].append({"recession": name, "nber_peak": c["peak"], "oil_top": top, "months_after_nber_peak": (top - c["peak"]).n, "top": w.max(), "low": cl[low], "oil_low": low})  # fmt: skip
    return out


def fed(d: Data) -> dict:
    out = {}
    for name, (a, b) in FED.items():
        a, b = pd.Timestamp(a), pd.Timestamp(b)
        r = d.day[(d.day.index > a) & (d.day.index <= b)]
        out[name] = {t: growth(r[t]) for t in CORE + OTHERS}
        out[name]["crude"] = float(d.curve["CL"][1].asof(b) / d.curve["CL"][1].asof(a) - 1)  # fmt: skip
    return out


def periods(d: Data) -> dict:
    """The same 10% volatility a year, above cash, one constant per fund over the whole window (display only)."""
    names = CORE + OTHERS
    day = d.day.loc["2007-05-01":, names].sub(d.cash_day, axis=0)
    k = 0.10 / (day.std() * np.sqrt(252))
    scaled = day * k
    m = (1 + scaled).groupby(scaled.index.to_period("M")).prod() - 1
    raw = d.month.loc["2007-05":, names]
    bad = raw["SPY"][raw["SPY"] <= raw["SPY"].quantile(0.10)].index
    out: dict = {"months": len(m), "bad_months": len(bad), "bad_list": [str(x) for x in bad], "funds": {}}  # fmt: skip
    for t in names:
        s = scaled[t].dropna()
        row = {
            "multiple": k[t],
            "sharpe": s.mean() / s.std() * np.sqrt(252),
            "fall": max_fall(s),
            "bad_mean": m.loc[bad, t].mean(),
            "bad_median": m.loc[bad, t].median(),
            "bad_up": int((m.loc[bad, t] > 0).sum()),
            "raw_bad_mean": raw.loc[bad, t].mean(),
        }
        for p, (a, b) in PERIODS.items():
            x = s.loc[a:b]
            row[p] = {"sharpe": x.mean() / x.std() * np.sqrt(252), "per_year": x.mean() * 252, "fall": max_fall(x), "vol": x.std() * np.sqrt(252)}  # fmt: skip
        out["funds"][t] = row
    b22 = bad[bad.year == 2022]
    out["bad_2022"] = {"n": len(b22), "ief_down": int((raw.loc[b22, "IEF"] < 0).sum())}
    out["ief_bad_mean_without_2008"] = m.loc[bad[bad.year != 2008], "IEF"].mean()
    y = raw.groupby(raw.index.year).apply(lambda g: (1 + g).prod() - 1)
    out["years"] = {t: {int(a): b for a, b in y[t].items()} for t in names}
    return out


def relations(d: Data) -> dict:
    names = CORE + OTHERS
    m = d.month.loc["2007-05":, names]
    bad = m["SPY"] <= m["SPY"].quantile(0.10)
    out: dict = {"all": {}, "bad": {}, "without_spring_2020": {}, "by_period": {}}
    calm = ~m.index.isin(SPRING_2020)
    for o in OTHERS:
        out["all"][o] = {t: m[t].corr(m[o]) for t in names if t != o}
        out["bad"][o] = {t: m.loc[bad, t].corr(m.loc[bad, o]) for t in names if t != o}
        out["without_spring_2020"][o] = {t: m.loc[calm, t].corr(m.loc[calm, o]) for t in names if t != o}  # fmt: skip
        out["by_period"][o] = {p: {t: m.loc[a:b, t].corr(m.loc[a:b, o]) for t in names if t != o} for p, (a, b) in PERIODS.items()}  # fmt: skip
    y = m.groupby(m.index.year).apply(lambda g: (1 + g).prod() - 1)
    full = y[y.index > 2007]
    both = full[(full["SPY"] < 0) & (full["IEF"] < 0)]
    out["both_fell_years"] = {int(k): {t: v[t] for t in names} for k, v in both.iterrows()}  # fmt: skip
    pair = m[(m["SPY"] < 0) & (m["IEF"] < 0)]
    out["both_fell_months"] = {"n": len(pair), "mean": {t: pair[t].mean() for t in names}, "median": {t: pair[t].median() for t in names}, "up": {t: int((pair[t] > 0).sum()) for t in names}}  # fmt: skip
    out["pair_all"] = {f"{a}-{b}": m[a].corr(m[b]) for i, a in enumerate(CORE) for b in CORE[i + 1 :]}  # fmt: skip
    out["n"], out["n_bad"] = len(m), int(bad.sum())
    return out


def season(d: Data) -> dict:
    out = {}
    for root, y0 in (("NG", 1994), ("RB", 2006)):
        c = d.curve[root]
        p = month_mean(c[1])
        p = p[(p.index.year >= y0) & (p.index.year <= 2023)]
        rel = p / p.groupby(p.index.year).transform("mean") - 1
        full = p.groupby(p.index.year).transform("count") == 12
        rel = rel[full]
        gap = np.log(c[2] / c[1]).dropna()
        gap = gap[(gap.index.year >= y0) & (gap.index.year <= 2023)]
        gm = month_mean(gap)
        g = rel.groupby(rel.index.month)
        out[root] = {
            "years": int(rel.index.year.nunique()),
            "first_year": int(rel.index.year.min()),
            "mean": g.mean().tolist(),
            "median": g.median().tolist(),
            "low": g.quantile(0.25).tolist(),
            "high": g.quantile(0.75).tolist(),
            "above": g.apply(lambda s: int((s > 0).sum())).tolist(),
            "gap_mean": gm.groupby(gm.index.month).mean().tolist(),
            "gap_median": gm.groupby(gm.index.month).median().tolist(),
        }
    return out


def signal(d: Data) -> dict:
    """How often the nearest contract cost more than the next one (month ends, and all sessions as a check)."""
    out = {}
    for root in ("CL", "NG"):
        c = d.curve[root].dropna(subset=[1, 2])
        back = c[1] > c[2]
        me = month_last(back).loc[:"2024-03"]
        w = me.loc["2010-07":]
        ws = back.loc["2010-07-01":"2024-03-28"]
        out[root] = {
            "by_year": {int(k): v for k, v in me.groupby(me.index.year).mean().items() if k <= 2023},  # fmt: skip
            "share_all": float(me.mean()),
            "n_all": len(me),
            "share_card_window": float(w.mean()),
            "n_card_window": len(w),
            "share_sessions_card_window": float(ws.mean()),
            "flips_card_window": int((w.astype(int).diff().abs() == 1).sum()),
            "by_calendar_month": me.groupby(me.index.month).mean().tolist(),
        }
    return out


def main() -> None:
    d = Data()
    OUT.mkdir(exist_ok=True)
    lag = lag_by_year(d)
    ung = pd.DataFrame(lag["UNG"]["rows"])
    typical = int(ung.iloc[(ung["gap"] - ung["gap"].median()).abs().argsort().iloc[0]]["year"])  # fmt: skip
    res = {
        "products": products(d),
        "lag": lag,
        "same_oil": same_oil(d),
        "example": {"NG": one_roll(d, "NG", typical), "CL": one_roll(d, "CL", 2022)},
        "distribution": distribution(d),
        "spring_2020": spring_2020(d),
        "macro": macro(d),
        "recessions": recessions(d),
        "fed": fed(d),
        "periods": periods(d),
        "relations": relations(d),
        "season": season(d),
        "signal": signal(d),
    }
    hist = {}
    for t in ("USO", "UNG", "GSG", "GLD"):
        x = d.day[t].dropna()
        z = ((x - x.mean()) / x.std()).clip(-9.99, 9.99)
        n, _ = np.histogram(z, bins=np.arange(-10, 10.01, 0.5))
        hist[t] = {"counts": n.tolist(), "n": len(x)}
    charts = {"hist": hist}
    for k in ("cpi_yoy_monthly", "gsg_12m", "gld_12m"):
        charts[k] = res["macro"].pop(k)
    (OUT / "numbers.json").write_text(json.dumps(clean(res), ensure_ascii=False, indent=1) + "\n")  # fmt: skip
    (OUT / "charts.json").write_text(json.dumps(clean(charts), ensure_ascii=False) + "\n")  # fmt: skip
    print("wrote", OUT)


if __name__ == "__main__":
    main()
