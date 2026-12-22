"""IDEA-069 EDA: the calendar score, its placebos and the two spread statistics.

2026-12-22: researcher session rf-team-g160-bond-state (G269). The score itself is IDEA-056's
``same_window_seasonality``, unchanged. ``placebo`` is the same construction on the windows a
number of sessions earlier or later than the same date.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.seasonality import same_window_seasonality

HERE = Path(__file__).resolve().parent
YEAR, WIN, KMAX, KMIN, OFFSET = 252, 21, 20, 5, 63

_spec = importlib.util.spec_from_file_location(
    "idea068_groups",
    HERE.parent / "2026-12-02_eda_idea068_linked_baskets" / "linked.py",
)
groups = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(groups)

UNIVERSE, US, COUNTRY, THEMES = (
    groups.UNIVERSE,
    groups.US,
    groups.COUNTRY,
    groups.GLOBAL_THEME,
)


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = index.to_series()
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().values)


def score(tr: pd.DataFrame, max_years: int = KMAX) -> pd.DataFrame:
    """IDEA-056's score on a total-return index (date × name)."""
    bundle = SignalBundle(
        research_clock=tr.index[-1], data={"etf_bars": {"tr_index": tr}}
    )
    return same_window_seasonality(
        bundle, {"targets": list(tr.columns), "max_years": max_years}
    )


def placebo(
    tr: pd.DataFrame, offset: int, kmax: int = KMAX, kfirst: int = 1
) -> pd.DataFrame:
    """The score with each earlier window moved ``offset`` sessions (positive: later than the same date).

    The drift taken off is the score's own. ``offset=0`` is the score itself (checked in code_test.py).
    """
    logp = np.log(tr.where(tr > 0))
    zero = pd.DataFrame(0.0, index=logp.index, columns=logp.columns)
    total, n = zero.copy(), zero.copy()
    count, span_start = zero.copy(), zero * np.nan
    for k in range(kfirst, kmax + 1):
        same = logp.shift(k * YEAR - WIN) - logp.shift(k * YEAR)
        ok = same.notna()
        count = count + ok
        span_start = span_start.where(~ok, logp.shift(k * YEAR))
        other = logp.shift(k * YEAR - offset - WIN) - logp.shift(k * YEAR - offset)
        total = total + other.fillna(0.0)
        n = n + other.notna()
    drift = WIN * (logp - span_start) / (count * YEAR).where(count > 0)
    out = total / n.where(n > 0) - drift
    return out.where((count >= KMIN) & (n >= KMIN))


def scores(tr: pd.DataFrame, start: str = "2005-01-01") -> dict:
    """Month-end score and the two placebos, blank where any of the three is missing."""
    ends = month_ends(tr.index)
    ends = ends[ends >= pd.Timestamp(start)]
    z = score(tr).loc[ends]
    early, late = placebo(tr, -OFFSET).loc[ends], placebo(tr, OFFSET).loc[ends]
    both = z.notna() & early.notna() & late.notna()
    return {
        "Z": z,
        "early": early.where(both),
        "late": late.where(both),
        "Zb": z.where(both),
    }


def spread_ratio(s: dict, names=None, min_names: int = 5) -> pd.DataFrame:
    """Per month-end: the score's cross-sectional spread over the placebo's.

    ``ratio`` divides by the mean of the two placebos' own spreads (same noise as one score).
    ``as_written`` divides by the spread of their average (the plan's wording; see the amendment).
    """
    cols = (
        list(s["Zb"].columns)
        if names is None
        else [c for c in names if c in s["Zb"].columns]
    )
    z, a, b = s["Zb"][cols], s["early"][cols], s["late"][cols]
    ok = z.count(axis=1) >= min_names
    top = z.std(axis=1)
    return pd.DataFrame(
        {
            "ratio": top / ((a.std(axis=1) + b.std(axis=1)) / 2),
            "as_written": top / ((a + b) / 2).std(axis=1),
        }
    )[ok]


def country_minus_us(s: dict) -> pd.DataFrame:
    """Per month-end: mean absolute score, countries minus US funds, and the same on the placebos."""

    def diff(f: pd.DataFrame) -> pd.Series:
        a = f[[c for c in COUNTRY if c in f.columns]].abs()
        b = f[[c for c in US if c in f.columns]].abs()
        return (a.mean(axis=1) - b.mean(axis=1)).where(
            (a.count(axis=1) >= 3) & (b.count(axis=1) >= 3)
        )

    real = diff(s["Zb"])
    fake = (diff(s["early"]) + diff(s["late"])) / 2
    return pd.DataFrame({"real": real, "placebo": fake, "net": real - fake}).dropna()


def years_used(tr: pd.DataFrame) -> pd.DataFrame:
    """Earlier years in the score of each name on each date."""
    logp = np.log(tr.where(tr > 0))
    count = pd.DataFrame(0.0, index=logp.index, columns=logp.columns)
    for k in range(1, KMAX + 1):
        count = count + (logp.shift(k * YEAR - WIN) - logp.shift(k * YEAR)).notna()
    return count.where(count >= KMIN)


def noise_units(tr: pd.DataFrame, s: dict) -> pd.DataFrame:
    """The score in units of its own noise: Z over (21-session sd of the name / square root of its years).

    With no calendar the mean of the square is near 1 (a little under, since the name's own average is taken
    off); a calendar pushes it above 1. The sd is from the name's daily returns up to the date.
    """
    sd = np.log(tr.where(tr > 0)).diff().expanding(min_periods=YEAR).std() * np.sqrt(
        WIN
    )
    return s["Z"] / (sd / np.sqrt(years_used(tr))).loc[s["Z"].index]
