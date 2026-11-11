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
