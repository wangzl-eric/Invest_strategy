"""IDEA-070: the momentum spread, its gate and the descriptions of the gate (eda_plan.md and its amendment).

2026-12-23: researcher session rf-team-g160-bond-state (G270). Nothing here pairs the gate with a later return: the
spread of month m is the return of the 21 sessions that end at m, and the thirds are formed at m-1.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.spec import SignalInput
from knowledge.shared.eda.data import check_clock
from knowledge.shared.eda.panels import momentum_12_1

HERE = Path(__file__).resolve().parent
SAMPLE_START = pd.Timestamp("2001-02-01")
MIN_NAMES = 15

_spec = importlib.util.spec_from_file_location(
    "idea068_groups",
    HERE.parent / "2026-12-02_eda_idea068_linked_baskets" / "linked.py",
)
groups = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(groups)

UNIVERSE = groups.UNIVERSE
US_STYLE, US_SECTOR, US_INDUSTRY = groups.US_STYLE, groups.US_SECTOR, groups.US_INDUSTRY
COUNTRY, THEMES = groups.COUNTRY, groups.GLOBAL_THEME


def load(clock=None) -> SimpleNamespace:
    """Total-return index, as-traded close and volume of the 77 funds, from the lake, cut at the clock."""
    when = check_clock(clock, None)
    bars = load_bundle(
        [SignalInput(kind="etf_bars", ids=list(UNIVERSE))],
        research_clock=when,
        start="1990-01-01",
    ).data["etf_bars"]
    frames = {
        k: bars[k].reindex(columns=UNIVERSE).loc[:when]
        for k in ("tr_index", "ret_total", "close", "volume")
    }
    keep = frames["ret_total"]["SPY"].notna()
    return SimpleNamespace(**{k: v.loc[keep] for k, v in frames.items()})


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = index.to_series()
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().values)


def month_return(tr: pd.DataFrame) -> pd.DataFrame:
    """Total return over the 21 sessions to each date."""
    return tr / tr.shift(21) - 1


def month_table(tr: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """One row per month-end m: the thirds formed at m-1, their 21-session returns to m, F and the gate.

    Returns the table and ``{m: (top names, bottom names)}``.
    """
    ends = month_ends(tr.index)
    y = momentum_12_1(tr)
    r = month_return(tr)
    rows, members = [], {}
    for prev, m in zip(ends[:-1], ends[1:]):
        if m < SAMPLE_START:
            continue
        have = y.loc[prev].notna() & r.loc[m].notna()
        n = int(have.sum())
        if n < MIN_NAMES:
            continue
        k = n // 3
        order = y.loc[prev][have].sort_values(kind="stable").index
        bottom, top = list(order[:k]), list(order[-k:])
        f = float(r.loc[m, top].mean() - r.loc[m, bottom].mean())
        members[m] = (top, bottom)
        rows.append(
            {
                "month": m,
                "n": n,
                "k": k,
                "top": float(r.loc[m, top].mean()),
                "bottom": float(r.loc[m, bottom].mean()),
                "F": f,
                "G": float(f > 0),
            }
        )
    return pd.DataFrame(rows).set_index("month"), members


def market_table(tr: pd.DataFrame, months: pd.DatetimeIndex) -> pd.DataFrame:
    """SPY beside each month: the month, the 63 sessions before it, and the window that formed the thirds."""
    spy = tr["SPY"]
    ends = month_ends(tr.index)
    prev = pd.Series(ends[:-1], index=ends[1:]).loc[months]
    return pd.DataFrame(
        {
            "spy_month": (spy / spy.shift(21) - 1).loc[months],
            "spy_prior63": (spy.shift(21) / spy.shift(84) - 1).loc[months],
            "spy_year": momentum_12_1(spy).loc[prev.values].values,
            "spy_2y": (spy / spy.shift(504) - 1).loc[months],
        },
        index=months,
    )


def volume_ratio(
    close: pd.DataFrame, volume: pd.DataFrame, members: dict
) -> pd.DataFrame:
    """Top third's mean 21-session dollar volume over the bottom third's, and against its own past 12 months."""
    usd = (close * volume).rolling(21, min_periods=15).mean()
    ratio = pd.Series(
        {
            m: usd.loc[m, t].mean() / usd.loc[m, b].mean()
            for m, (t, b) in members.items()
        }
    )
    return pd.DataFrame(
        {"ratio": ratio, "rel": ratio / ratio.shift(1).rolling(12).mean() - 1}
    )


def runs(flag: pd.Series) -> list[int]:
    """Lengths of the unbroken stretches where ``flag`` is true."""
    out, n = [], 0
    for v in flag.astype(bool):
        if v:
            n += 1
        elif n:
            out.append(n)
            n = 0
    if n:
        out.append(n)
    return out


def ic_difference(on: pd.Series, off: pd.Series, lags: int = 1) -> dict:
    """On minus off of two monthly IC series that share no month: one regression with a Newey-West error."""
    from knowledge.shared.eda.stats import ols_hac

    ic = pd.concat([on, off]).sort_index()
    assert ic.index.is_unique, "a month is in both groups"
    d = ic.index.isin(off.index).astype(float)
    fit = ols_hac(ic.to_numpy(), np.column_stack([np.ones(len(ic)), d]), lags=lags)
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {
        "on_mean": float(fit["beta"][0]),
        "off_mean": float(fit["beta"][0]) + b,
        "on_minus_off": -b,
        "se": se,
        "t": -b / se,
        "months_on": int((d == 0).sum()),
        "months_off": int(d.sum()),
    }
