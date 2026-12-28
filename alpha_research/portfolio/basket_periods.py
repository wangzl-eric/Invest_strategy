"""What the basket page's 危机时期 block computes itself (G293).

The stretches are those of :mod:`alpha_research.portfolio.bad_times` and the holdings those of
:mod:`alpha_research.portfolio.held` (G309): no rule for either is set here, and nothing is a test (no pass, no threshold,
no count of tries). Here: what a holding is by its class of fund, a year's pace and volatility of some days, and whether
a fall of the share market is still under way. Plain functions of the series handed in.
"""

from __future__ import annotations

from typing import Dict, Mapping, Optional, Tuple

import pandas as pd

from alpha_research.portfolio import bad_times as bt
from alpha_research.portfolio.basket import YEAR

#: what the funds in a book's holdings are, by the words the page shows, over the tickers of ``config/universe/``; a
#: ticker not listed here is :data:`OTHER`
CLASSES: Mapping[str, Tuple[str, ...]] = {
    "股票": tuple(
        (
            "SPY QQQ IWM EFA EEM EWJ VGK INDA QUAL USMV IWD IWN IWO MTUM SCHD IJH RSP "  # markets and styles
            "XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY IYR VOX "  # sectors
            "SMH IGV FDN CIBR SKYY BOTZ KBE KRE KIE XBI IHI XHB XRT ITA IYT XOP OIH AMLP GDX GDXJ SILJ COPX XME URA "
            "ICLN LIT IGF MOO KWEB "  # industries
            "FXI EWT EWY EWZ EWW EWC EWU EWG EWQ EWL EWA EWH EZA EWS EWI EWP ILF AAXJ VNM KSA EIDO"  # countries
        ).split()
    ),
    "中长期美债": ("IEI", "IEF", "TLT", "ZROZ", "TIP"),
    "信用债": tuple("LQD HYG EMB EMLC BKLN CWB PFF ANGL FALN HYBB SHYG VCSH IGSB".split()),
    "其他债券": ("AGG", "MBB", "MUB", "FLOT"),
    "商品": tuple(
        "GLD SLV IAU PPLT PALL USO USL BNO UNG DBO CPER DBA CORN SOYB WEAT GSG".split()
    ),
    "短债": ("SHY", "SGOV", "BIL"),
    "外汇期货": tuple("6A 6B 6C 6E 6J 6M 6N 6S".split()),
    "波动率": ("VIXY", "VIXM", "VXX", "UVXY", "SVXY"),
}
OTHER = "其他"
FLOOR = 5e-4


def by_class(rows: pd.DataFrame) -> Dict[str, Tuple[float, float]]:
    """(long, short) by class: the average over the rows of a holdings table (date x fund, shares of the book's money)."""
    of = {fund: name for name, funds in CLASSES.items() for fund in funds}
    out: Dict[str, Tuple[float, float]] = {}
    for name in (*CLASSES, OTHER):
        x = rows[[c for c in rows.columns if of.get(str(c), OTHER) == name]].fillna(0.0)
        long = float(x.clip(lower=0.0).sum(axis=1).mean())
        short = float(x.clip(upper=0.0).sum(axis=1).mean())
        if long >= FLOOR or short <= -FLOOR:
            out[name] = (long, short)
    return out


def yearly(daily: pd.Series) -> Tuple[Optional[float], Optional[float]]:
    """The average day as a year's (times 252) and the volatility a year of some days' returns; (None, None) where
    there are fewer than two days."""
    if len(daily) < 2:
        return None, None
    return float(252.0 * daily.mean()), float(daily.std(ddof=1) * YEAR)


def still_open(level: pd.Series, fall: pd.DatetimeIndex) -> bool:
    """A fall of :func:`bad_times.crashes` is still under way where no close after its low has been the highest of the
    last 252 sessions (``level``: the total return index the falls were read from)."""
    high = level.rolling(bt.HIGH_SESSIONS, min_periods=1).max()
    after = level.loc[fall[-1] :].iloc[1:]
    return not bool((after >= high.loc[after.index]).any())
