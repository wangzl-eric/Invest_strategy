"""Forced-flow signals (2026-11-03, IDEA-006).

A benchmarked balanced mandate rebalances into the sleeve that fell: its flow is a
decreasing function of the sleeves' relative return since the last rebalance, so it is
contrarian by construction (IDEA-006). Harvey, Mazzoleni & Melone (2025, NBER w33554) track
a 60/40 book rebalanced on a calendar rule in the last week of each month and find that an
equity overweight is followed by lower equity returns over the next day.

* ``rebalance_flow_6040`` — the month-to-date drift of a 60/40 book from its target, scored
  only in the last week of the month (the calendar rebalancer's window): the equity leg
  scores ``-drift`` (it is sold when overweight), the bond legs ``+drift``.

The window is the last ``window_days`` weekdays of the calendar month, computed from the
date alone (holidays ignored), so no future session is needed to place a date in it. Drift
uses total-return closes up to t and the close of the previous month's last session, so the
score is known after the close of t and is never pre-shifted.
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

_FAST = {
    "equity": "SPY",
    "bond": "TLT",
    "trade_equity": ["SPY"],
    "trade_bonds": ["TLT"],
    "equity_weight": 0.6,
    "window_days": 5,
}


def weekdays_left_in_month(index: pd.DatetimeIndex) -> pd.Series:
    """Weekdays after each date up to and including the month's last calendar day."""
    start = (index + pd.Timedelta(days=1)).values.astype("datetime64[D]")
    end = (index + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)).values.astype(
        "datetime64[D]"
    )
    return pd.Series(np.busday_count(start, end), index=index)


def month_to_date_drift(
    tr: pd.DataFrame, equity: str, bond: str, w: float
) -> pd.Series:
    """Equity weight minus target of a book reset to ``w`` at the previous month-end close."""
    px = tr[[equity, bond]]
    month = px.index.to_period("M")
    last_close = px.groupby(month).tail(1)
    # the base of month m is the last session of month m-1
    base = last_close.copy()
    base.index = last_close.index.to_period("M") + 1
    base = base.reindex(month)
    base.index = px.index
    growth = px / base
    eq = w * growth[equity]
    return eq / (eq + (1.0 - w) * growth[bond]) - w


@signal("rebalance_flow_6040", example_params=_FAST)
def rebalance_flow_6040(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Lean with a 60/40 calendar rebalancer's month-end flow (IDEA-006).

    ``drift`` = month-to-date equity overweight of a 60/40 ``equity``/``bond`` book reset at
    the previous month-end close. In the last ``window_days`` weekdays of the month the
    ``trade_equity`` legs score ``-drift`` and the ``trade_bonds`` legs ``+drift``; outside
    the window the score is NaN (no view). Continuous: the flow is proportional to the drift.
    """
    eq, bd = params.get("equity", "SPY"), params.get("bond", "IEF")
    w = float(params.get("equity_weight", 0.6))
    window = int(params.get("window_days", 5))
    tr = bundle.etf("tr_index")
    drift = month_to_date_drift(tr, eq, bd, w)
    in_window = weekdays_left_in_month(tr.index) < window
    trace.record("month_to_date_drift", drift.rename("drift"))
    drift = drift.where(in_window)
    out = {t: -drift for t in params.get("trade_equity", [eq])}
    out.update({t: drift for t in params.get("trade_bonds", [bd])})
    scores = pd.DataFrame(out, index=tr.index)
    return scores.where(tr.reindex(columns=scores.columns).notna())
