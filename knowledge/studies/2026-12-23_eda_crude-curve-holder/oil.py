"""Shared readers and same-month arithmetic for the IDEA-060 EDA (lake only, no later return).

Every table here pairs a month with itself: the state of a month is the sign of its own
average slope, and the return is the return of that same month. Nothing looks ahead.

Created 2026-12-23.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.returns import (
    held_returns,
    last_trade_dates,
    nearby_panel,
)
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_eia_futures import EIA_ID
from alpha_research.quant_data.pipelines.ingest_fred import FRED_ID
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer
from knowledge.shared.eda.data import check_clock, load_cash, load_etf_panel, load_fred
from knowledge.shared.eda.explore import nber_cycles, recession_months

START = pd.Timestamp("1993-01-01")  # RES-001 reserves 1970 to 1992
FUNDS = ["USO", "USL", "DBO", "BNO", "GSG", "XLE", "XOP", "SPY", "IEF", "GLD"]
MACRO = [
    "CPIAUCSL",
    "DTB3",
    "DFF",
    "DTWEXBGS",
    "DFII10",
    "INDPRO",
    "BAA",
    "AAA",
]


@lru_cache(maxsize=None)
def nearby(product: str = "CL") -> pd.DataFrame:
    """Settles of contracts 1 to 4 from 1993, rows outside the window never loaded."""
    lake = DataLakeConfig(root=QuantDataSettings.from_env().data_lake_root)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=EIA_ID)
    frame = pd.read_parquet(
        root / f"product={product}" / "part-000.parquet",
        filters=[("date", ">=", START), ("date", "<=", check_clock())],
    )
    return nearby_panel(frame.assign(product=product), product)


def slope(panel: pd.DataFrame, near: int = 1, far: int = 2) -> pd.Series:
    """Near contract over far contract minus one, per month of distance; above 0 = backwardation."""
    return ((panel[near] / panel[far] - 1) / (far - near)).dropna()


@lru_cache(maxsize=None)
def rolled() -> pd.Series:
    """Daily return of owning crude contract 2 and moving out one contract after each expiry."""
    p = nearby("CL")
    exp = last_trade_dates("CL", 1992, 2025)
    return held_returns(p, exp)["ret"].dropna()


@lru_cache(maxsize=None)
def funds() -> dict:
    return load_etf_panel(FUNDS)


def month(s: pd.Series, how: str = "last") -> pd.Series:
    g = s.dropna().groupby(s.dropna().index.to_period("M"))
    return getattr(g, how)()


def full_months(s: pd.Series) -> pd.Series:
    """Drop the last EIA month (five days of 2024-04)."""
    return s[s.index <= pd.Period("2024-03", "M")]


@lru_cache(maxsize=None)
def monthly() -> pd.DataFrame:
    """One row a month, 1993-01 to 2024-03: same-month state, front change, roll, funds (logs)."""
    p = nearby("CL")
    s12 = slope(p)
    out = pd.DataFrame(
        {
            "s_avg": month(s12, "mean"),
            "s_end": month(s12),
            "s14_end": month(slope(p, 1, 4)),
            "s24_end": month(slope(p, 2, 4)),
            "share_cont": month((s12 < 0).astype(float), "mean"),
            "front": month(p[1]),
        }
    )
    out["d_front"] = np.log(out["front"]).diff()
    r = rolled()
    out["rolled"] = month(np.log1p(r), "sum")
    out["roll"] = out["rolled"] - out["d_front"]
    ret = funds()["ret"]
    days = ret.index
    out["cash"] = month(np.log1p(load_cash(days)), "sum")
    for f in FUNDS:
        m = np.log1p(ret[f].dropna())
        n = month(m, "count")
        out[f] = month(m, "sum").where(n >= 15)
    out = full_months(out)
    out["state"] = np.where(out["s_avg"] < 0, "contango", "backwardation")
    return out.iloc[1:]  # the first month has no earlier front price


@lru_cache(maxsize=None)
def macro_monthly() -> pd.DataFrame:
    """FRED series as known on each trading day (publication lag applied), last value of the month."""
    f = load_fred(MACRO, on=funds()["ret"].index)
    m = f.groupby(f.index.to_period("M")).last()
    m["cpi_yoy"] = 100 * (m["CPIAUCSL"] / m["CPIAUCSL"].shift(12) - 1)
    m["ip_yoy"] = 100 * (m["INDPRO"] / m["INDPRO"].shift(12) - 1)
    m["usd_yoy"] = 100 * (m["DTWEXBGS"] / m["DTWEXBGS"].shift(12) - 1)
    m["credit"] = m["BAA"] - m["AAA"]
    return m


@lru_cache(maxsize=None)
def macro_happened() -> pd.DataFrame:
    """Macro series in the month they describe, not the month they were published: for "what went with what" only.

    The published-date reader is wrong for this. FRED's recession flag carries a 700-day lag there, so its
    "recession" months are the ones about two years after each recession. NBER dates come from the shared file.
    """
    lake = DataLakeConfig(root=QuantDataSettings.from_env().data_lake_root)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=FRED_ID)
    x = {}
    for k in ("CPIAUCSL", "INDPRO", "BAA", "AAA"):
        d = pd.read_parquet(root / f"series_id={k}" / "part-000.parquet")
        d = d[
            pd.to_datetime(d["value_available_at"], utc=True).dt.tz_localize(None)
            <= check_clock()
        ]
        x[k] = d.set_index(pd.PeriodIndex(d["date"], freq="M"))["value"].dropna()
    known = macro_monthly()
    m = pd.DataFrame(x).reindex(known.index)
    m["cpi_yoy"] = 100 * (m["CPIAUCSL"] / m["CPIAUCSL"].shift(12) - 1)
    m["ip_yoy"] = 100 * (m["INDPRO"] / m["INDPRO"].shift(12) - 1)
    m["credit"] = m["BAA"] - m["AAA"]
    m["recession"] = recession_months(nber_cycles(), m.index)
    for k in ("DTB3", "DFF", "DFII10", "usd_yoy"):  # daily series, known the next day
        m[k] = known[k]
    return m


def near_or_far() -> pd.DataFrame:
    """USO and USL, monthly return above cash, both scaled to 10% volatility a year over the whole window."""
    m = monthly().dropna(subset=["USO", "USL"])
    x = np.expm1(m[["USO", "USL"]]).sub(np.expm1(m["cash"]), axis=0)
    x = x * (0.10 / (x.std() * np.sqrt(12)))
    return x.assign(gap=x["USL"] - x["USO"], state=m["state"])


def full_tank_months(index: pd.PeriodIndex) -> np.ndarray:
    """2008-11 to 2009-06 and 2015 to 2016: the two stretches named on the page (chosen after the first run)."""
    late08 = (index >= pd.Period("2008-11", "M")) & (index <= pd.Period("2009-06", "M"))
    return late08 | np.isin(index.year, (2015, 2016))


def spells(state: pd.Series) -> pd.DataFrame:
    """Runs of the same value: start, end, length."""
    g = (state != state.shift()).cumsum()
    return pd.DataFrame(
        [
            {"state": x.iloc[0], "start": x.index[0], "end": x.index[-1], "n": len(x)}
            for _, x in state.groupby(g)
        ]
    )


@lru_cache(maxsize=None)
def front_holder(k: int = 8) -> pd.Series:
    """Daily return of owning contract 1 and moving to contract 2 ``k`` sessions before it stops trading.

    USO's published rule until the spring of 2020 was about this: the nearest contract, moved
    out around two weeks before expiry."""
    d = nearby("CL")[[1, 2]].dropna()
    exp = last_trade_dates("CL", 1992, 2025)
    idx = d.index
    nxt = np.searchsorted(exp.values, idx.values, "left")
    last = np.searchsorted(idx.values, exp.values[nxt], "right") - 1
    held = np.where(last - np.arange(len(idx)) <= k, 2, 1)
    out = [np.nan]
    for i in range(1, len(idx)):
        crossed = nxt[i] != nxt[i - 1]
        now = max(held[i - 1] - (1 if crossed else 0), 1)
        base = d.iloc[i - 1][held[i - 1]]
        out.append(d.iloc[i][now] / base - 1 if base > 0 else np.nan)
    return pd.Series(out, idx).dropna()


def same_volatility(months: pd.DataFrame, cash: pd.Series, target=0.10) -> pd.DataFrame:
    """Return over cash, Sharpe, worst drawdown and stress months with every column scaled to
    the same yearly volatility over the whole window (display only; simple monthly returns).
    """
    x = months.dropna()
    ex = x.sub(cash.reindex(x.index), axis=0)
    ex = ex * (target / (ex.std() * np.sqrt(12)))
    bad = x["SPY"] <= x["SPY"].quantile(0.1)
    tot = ex.add(cash.reindex(x.index), axis=0)
    grown = (1 + tot).cumprod()
    dd = (grown / grown.cummax().clip(lower=1) - 1).min()
    return pd.DataFrame(
        {
            "excess": 12 * ex.mean(),
            "sharpe": 12 * ex.mean() / target,
            "drawdown": dd,
            "bad_months": ex[bad].mean(),
            "skew": ex.skew(),
            "months": len(x),
            "bad_n": int(bad.sum()),
        }
    )


def fund_split(k: int = 8) -> pd.DataFrame:
    """USO's monthly log return in parts, while it held the nearest contract (2006-05 to 2020-03)."""
    m = monthly().loc["2006-05":"2020-03"]
    hold = month(np.log1p(front_holder(k)), "sum").reindex(m.index)
    out = pd.DataFrame({"front": m["d_front"], "roll": hold - m["d_front"]})
    out["bills"] = m["cash"]
    out["rest"] = m["USO"] - out.sum(axis=1)
    out["USO"] = m["USO"]
    return out
