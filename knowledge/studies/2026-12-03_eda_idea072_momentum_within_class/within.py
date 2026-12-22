"""IDEA-072: the score and its month-end tables (eda_plan.md and its amendment of 2026-12-22).

2026-12-22: researcher session rf-team-g160-bond-state (G267). Nothing here reads a later return; the two looks
are run by ``run_looks.py`` through ``predictive.run_look``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.signals.features.price import trailing_return
from knowledge.shared.eda.data import load_etf_panel

HERE = Path(__file__).resolve().parent
_TIMING = HERE.parent / "2026-12-03_eda_etf_daily_timing" / "checks.py"
_spec = importlib.util.spec_from_file_location("daily_timing_checks", _TIMING)
_timing = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_timing)

START, FIRST_SCORE, MIN_NAMES = "2000-01-01", "2001-01-01", 3
ORDER = [
    "equity_us_sector_theme",
    "equity_international",
    "equity_us_broad_style",
    "commodities",
    "rates",
    "credit",
]


def classes() -> pd.Series:
    """Ticker -> one of the six classes (the map of the daily-timing study, unchanged)."""
    return _timing.core_universe()


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = index.to_series()
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().values)


def members(cls: pd.Series) -> dict:
    return {c: list(cls[cls == c].index) for c in ORDER if (cls == c).any()}


def rank_z(x: pd.DataFrame, cls: pd.Series) -> pd.DataFrame:
    """Rank inside the class, less its mean, over its standard deviation; a class needs MIN_NAMES funds."""
    out = pd.DataFrame(np.nan, index=x.index, columns=x.columns)
    for names in members(cls).values():
        r = x[names].rank(axis=1)
        z = r.sub(r.mean(axis=1), axis=0).div(r.std(axis=1).replace(0, np.nan), axis=0)
        out[names] = z.where(r.notna().sum(axis=1) >= MIN_NAMES, axis=0)
    return out


def demean_within(x: pd.DataFrame, cls: pd.Series) -> pd.DataFrame:
    """Each value less the equal-weight mean of its class's values that day."""
    out = x.copy()
    for names in members(cls).values():
        out[names] = x[names].sub(x[names].mean(axis=1), axis=0)
    return out


def residual_on_one_list(z: pd.DataFrame, one: pd.DataFrame) -> pd.DataFrame:
    """Month by month, what is left of the within-class rank after a line on the one-list rank."""
    out = pd.DataFrame(np.nan, index=z.index, columns=z.columns)
    for t in z.index:
        d = pd.concat([z.loc[t], one.loc[t]], axis=1, keys=["z", "one"]).dropna()
        if len(d) < 5:
            continue
        slope, const = np.polyfit(d["one"], d["z"], 1)
        out.loc[t, d.index] = d["z"] - const - slope * d["one"]
    return out


def thirds(z: pd.DataFrame, cls: pd.Series):
    """(winners, losers): inside each class the top and the bottom n // 3 funds, boolean frames."""
    top = pd.DataFrame(False, index=z.index, columns=z.columns)
    bottom = top.copy()
    for names in members(cls).values():
        sub = z[names]
        n = sub.notna().sum(axis=1)
        k = n // 3
        up = sub.rank(axis=1, method="first", ascending=False)
        down = sub.rank(axis=1, method="first", ascending=True)
        top[names] = up.le(k, axis=0)
        bottom[names] = down.le(k, axis=0)
    return top, bottom


def split_factors(close: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    """As-traded price ratio over total-return ratio, kept only where it is far from 1 (a split day)."""
    f = close / close.ffill().shift(1) / (1.0 + ret)
    return f.where((f > 1.3) | (f < 0.77))


def on_latest_shares(volume: pd.DataFrame, factors: pd.DataFrame) -> pd.DataFrame:
    """As-traded volume restated in today's share units (1 for 8 reverse split: factor 8, earlier volume / 8)."""
    later = factors.fillna(1.0).iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    return volume / later


def build(
    panel: dict, cls: pd.Series, volume_as_traded: bool = True
) -> SimpleNamespace:
    ret = panel["ret"]
    tr = (1.0 + ret.fillna(0)).cumprod().where(ret.notna().cummax())
    ends = month_ends(ret.index)
    ends = ends[ends >= pd.Timestamp(FIRST_SCORE)]
    mom = trailing_return(tr, 252, 21).loc[ends]
    z = rank_z(mom, cls)
    one = mom.rank(axis=1, pct=True) - 0.5
    factors = split_factors(panel["close"], ret)
    shares = (
        on_latest_shares(panel["volume"], factors)
        if volume_as_traded
        else panel["volume"]
    )
    return SimpleNamespace(
        panel=panel,
        cls=cls,
        ret=ret,
        tr=tr,
        ends=ends,
        mom=mom,
        z=z,
        one=one,
        rel=demean_within(ret, cls),
        resid=residual_on_one_list(z, one),
        factors=factors,
        shares=shares,
        dollars=panel["close"] * panel["volume"],
    )


def load(clock=None) -> SimpleNamespace:
    cls = classes()
    panel = load_etf_panel(list(cls.index), start=START, clock=clock)
    keep = panel["ret"]["SPY"].notna()
    panel = {k: v.loc[keep] for k, v in panel.items()}
    return build(panel, cls)


def beta_to(ret: pd.DataFrame, other: pd.Series, window: int = 63) -> pd.DataFrame:
    """Trailing beta of each fund to one series."""
    cov = ret.rolling(window, min_periods=50).cov(other)
    return cov.div(other.rolling(window, min_periods=50).var(), axis=0)
