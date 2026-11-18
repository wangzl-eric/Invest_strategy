"""Credit-versus-equity valuation wedge (2026-11-09, research autopilot, IDEA-017).

``credit_equity_wedge`` — both credit and equity are claims on the same firms' cash flows; when
credit is rich against its own history while equity is not, equity pays more per unit of the
same risk. The wedge is

    w_t = (1 - pct(credit spread)_t) - pct(equity valuation)_t

where ``pct`` is the percentile of today's value within its trailing ``window`` sessions
(today included; a full window is required). ``1 - pct(spread)`` is how rich credit is (a low
spread = rich), ``pct(valuation)`` how rich equity is. Positive = credit richer than equity:
prefer equity. The equity score is ``+w`` and every credit target's score is ``-w``; in a
cross-sectional screen the scores are demeaned, so only the sign of ``w`` sets the tilt.

Inputs (FRED, PIT-shifted to their availability dates, forward-filled on the trading calendar):
the credit spread (default BAA10Y, Moody's Baa minus the 10y Treasury) and the equity
valuation as the market value of nonfinancial corporate equities (Z.1, NCBEILQ027S) over
nominal GDP. Each series uses its own latest published value, so the ratio's two quarters may
differ by one; rows <= t only. Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.features.price import trailing_return
from alpha_research.signals.library.macro_spike import _series_on_calendar
from alpha_research.signals.registry import signal


def _trailing_pct(x: pd.Series, window: int) -> pd.Series:
    """Percentile of x_t within x_{t-window+1..t} (ties averaged), full window required."""
    return x.rolling(window, min_periods=window).rank(pct=True)


@signal(
    "credit_equity_wedge",
    example_params={
        "spread": "T10Y2Y",
        "equity_value": "T10Y2Y",
        "gdp": "DTB3",
        "window": 20,
        "equity": ["SPY"],
        "credit": ["HYG", "TLT"],
    },
)
def credit_equity_wedge(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """+w on the equity targets, -w on the credit targets (see module docstring)."""
    window = int(params.get("window", 2520))
    spread = _series_on_calendar(bundle, str(params.get("spread", "BAA10Y")))
    mv = _series_on_calendar(bundle, str(params.get("equity_value", "NCBEILQ027S")))
    gdp = _series_on_calendar(bundle, str(params.get("gdp", "GDP")))
    valuation = (mv / gdp.where(gdp > 0)).replace([np.inf, -np.inf], np.nan)
    credit_rich = 1.0 - _trailing_pct(spread.dropna(), window).reindex(spread.index)
    equity_rich = _trailing_pct(valuation.dropna(), window).reindex(valuation.index)
    w = (credit_rich - equity_rich).reindex(bundle.calendar)
    trace.record("credit_spread", spread.rename("credit_spread"))
    trace.record("equity_valuation", valuation.rename("equity_valuation"))
    trace.record("wedge", w.rename("wedge"))
    equity: List[str] = [str(t).upper() for t in params.get("equity", ["SPY"])]
    credit: List[str] = [str(t).upper() for t in params.get("credit", ["HYG", "LQD"])]
    out = {t: w for t in equity}
    out.update({t: -w for t in credit})
    return pd.DataFrame(out, index=w.index)


@signal("lt_reversal_xs", example_params={"lookback": 120, "skip": 20})
def lt_reversal_xs(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Long-horizon reversal across markets (2026-11-19, research autopilot, IDEA-062).

    score_i,t = -(px_i[t-skip] / px_i[t-lookback] - 1) on the total-return index: minus the
    return from ``lookback`` to ``skip`` sessions ago. With lookback 1260 and skip 252 this is
    the return over months t-60 to t-12 (the long-term reversal window of De Bondt & Thaler and
    of the Fama-French LT-reversal factor), so the most recent year, where momentum lives, is
    left out. Positive = a long-run loser, expected to recover against the others. A full
    window is required (NaN before ``lookback`` sessions of history). Rows <= t only; unshifted.
    """
    tr = bundle.etf("tr_index")
    tr = tr.where(tr > 0)
    past = trailing_return(
        tr, int(params.get("lookback", 1260)), int(params.get("skip", 252))
    )
    trace.record("lt_return", past)
    score = -past
    targets = params.get("targets")
    if targets:
        score = score[[str(t).upper() for t in targets]]
    return score.replace([np.inf, -np.inf], np.nan)


__all__ = ["credit_equity_wedge", "lt_reversal_xs"]
