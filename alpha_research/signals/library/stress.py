"""Market-wide stress states for conditional screens (2026-10-25, IDEA-047).

Single-column signals meant to be broadcast as a gate over every instrument of a book
(``conditioner.broadcast`` in ``alpha_research.signals.condition``). Every row t uses
rows <= t only: FRED values are keyed by availability date and forward-filled onto the
trading calendar; the realised-vol threshold is an *expanding* quantile, so it never
sees a later stress episode.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.features.price import realized_vol
from alpha_research.signals.registry import signal


@signal("vix_term_ratio", example_params={"num": "T10Y2Y", "den": "DTB3"})
def vix_term_ratio(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """VIX / VIX3M (FRED VIXCLS / VXVCLS): > 1 means one-month protection is priced
    above three-month. Column ``VIX_TERM``; NaN until both series exist."""
    num, den = params.get("num", "VIXCLS"), params.get("den", "VXVCLS")
    raw, cal = bundle.macro()[[num, den]], bundle.calendar
    # A Friday close is dated Saturday, the day it is available: carry it first, then take
    # the sessions. Taking the sessions first lost it, and Monday showed Thursday (G123).
    macro = raw.reindex(cal.union(raw.index)).ffill().reindex(cal)
    trace.record("vix_levels", macro)
    ratio = macro[num] / macro[den].where(macro[den] > 0)
    return ratio.replace([np.inf, -np.inf], np.nan).to_frame("VIX_TERM")


@signal("rv_stress", example_params={"symbol": "SPY", "window": 10, "min_periods": 60})
def rv_stress(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Trailing realised vol of ``symbol`` over its expanding ``q`` quantile (> 1 = stressed).

    The VERDICT-002 comparator for term-structure gates: with q = 0.975 it switches on about
    as often as VIX/VIX3M > 1.10, using only the past. Column ``RV_STRESS``.
    """
    sym = params.get("symbol", "SPY")
    rv = realized_vol(bundle.etf("tr_index")[[sym]], int(params.get("window", 21)))[sym]
    thr = rv.expanding(min_periods=int(params.get("min_periods", 252))).quantile(
        float(params.get("q", 0.975))
    )
    trace.record(
        "rv_and_threshold", pd.DataFrame({"realized_vol": rv, "threshold": thr})
    )
    return (rv / thr.where(thr > 0)).to_frame("RV_STRESS")


__all__ = ["rv_stress", "vix_term_ratio"]
