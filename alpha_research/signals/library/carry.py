"""Commodity curve carry mapped onto futures-backed commodity ETFs (2026-11-08, research autopilot).

``commodity_curve_carry`` (IDEA-053, *commodity-curve-carry-pays-the-hedger*): each target ETF
gets the annualised front-to-next log carry of the CME futures curve it holds (lake
``futures_curve.carry``; positive = backwardation, a long position rolls up the curve). The
quick screen ranks the ETFs cross-sectionally on it.

The curve features are keyed by availability date (PIT); each root is forward-filled onto the
ETF calendar for at most ``ffill_limit`` sessions (holidays that differ between the CME and the
NYSE). Scores are unshifted and NaN before an ETF trades.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

FFILL_LIMIT = 5


@signal(
    "commodity_curve_carry",
    inputs=("etf_bars", "futures_curve"),
    example_params={"roots": {"GLD": "GC", "EEM": "CL"}},
)
def commodity_curve_carry(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """The ``field`` (default ``carry``) of each ETF's underlying futures root.

    ``params["roots"]`` maps ETF ticker -> futures root, e.g. ``{"USO": "CL", "GLD": "GC"}``.
    """
    field = str(params.get("field", "carry"))
    limit = int(params.get("ffill_limit", FFILL_LIMIT))
    roots = {str(k).upper(): str(v).upper() for k, v in params["roots"].items()}
    curve = bundle.curve(field)
    cal = bundle.calendar
    px = bundle.etf("tr_index")
    out = {}
    for etf, root in roots.items():
        raw = curve[root]
        s = raw.reindex(cal.union(raw.index)).ffill(limit=limit).reindex(cal)
        trace.record(f"{root}_{field}", s.rename(f"{root}.{field}"))
        traded = px[etf].reindex(cal).notna() if etf in px.columns else False
        out[etf] = s.where(traded)
    return pd.DataFrame(out, index=cal)


__all__ = ["commodity_curve_carry"]


VOL_SESSIONS = 252
MIN_CURRENCIES = 6


@signal(
    "currency_carry_ranked",
    inputs=("futures_curve", "futures_returns"),
    example_params={
        "vol_sessions": 20,
        "min_names": 2,
    },  # for the guard tests only; the spec states its own
)
def currency_carry_ranked(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """The currency carry book's target on each session (G262, IDEA-067): the rank of each currency's carry less the
    middle rank, over that currency's own trailing volatility, re-centred to sum to zero.

    ``carry`` is keyed by the day a settle can be known and is carried forward at most ``ffill_limit`` sessions. The
    volatility is the standard deviation of the currency's last ``vol_sessions`` held-contract returns, over its own
    sessions. A session with fewer than ``min_names`` currencies that have both holds nothing.
    """
    field = str(params.get("field", "carry"))
    limit = int(params.get("ffill_limit", FFILL_LIMIT))
    window = int(params.get("vol_sessions", VOL_SESSIONS))
    min_names = int(params.get("min_names", MIN_CURRENCIES))
    curve, ret = bundle.curve(field), bundle.futures("ret")
    cal = bundle.calendar

    def on_sessions(x: pd.Series) -> pd.Series:
        return x.reindex(cal.union(x.index)).ffill(limit=limit).reindex(cal)

    carry, vol = {}, {}
    for root in curve.columns.intersection(ret.columns):
        carry[root] = on_sessions(curve[root].dropna())
        own = ret[root].dropna()
        vol[root] = on_sessions(own.rolling(window, min_periods=window).std().dropna())
        trace.record(f"{root}_{field}", carry[root].rename(f"{root}.{field}"))
        trace.record(f"{root}_vol", vol[root].rename(f"{root}.vol"))
    vol = pd.DataFrame(vol, index=cal)
    have = pd.DataFrame(carry, index=cal).notna() & vol.gt(0)
    rank = pd.DataFrame(carry, index=cal).where(have).rank(axis=1)
    x = rank.sub(rank.mean(axis=1), axis=0) / vol.where(have)
    out = x.sub(x.mean(axis=1), axis=0)
    out.loc[have.sum(axis=1) < min_names] = float("nan")
    return out
