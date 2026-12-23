"""Reserve drain in units of bank assets (2026-11-06, IDEA-016, research autopilot).

IDEA-016 (*flat-balance-sheet-is-tightening*): currency and the Treasury's cash balance are
senior claims on the Fed's asset side, so reserves are the residual. A balance sheet that does
not grow at its neutral rate drains reserves relative to bank assets, and banks' liquidity
needs scale with their assets. The card's own unit is the drift of reserves in percentage
points of bank assets per year.

* ``reserve_drain`` — the change over ``window`` sessions of
  reserves (FRED WRESBAL, $mn) over total assets of all commercial banks (FRED
  TLAACBW027SBOG, $bn), in percentage points. Positive = reserves growing faster than bank
  balance sheets (easing), negative = drain. Broadcast as the same score on every target ETF
  (a single liquidity regime for equity and duration sizing).

Each series is forward-filled on its own availability dates (``pit.available_dates``: WRESBAL
Friday, Saturday after a Thursday holiday; H.8 the second Saturday after), so every row t uses
only values published by t. Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

_FAST = {"window": 21, "reserves": "DTB3", "bank_assets": "T10Y2Y"}


def reserve_ratio(
    bundle: SignalBundle, reserves: str = "WRESBAL", bank_assets: str = "TLAACBW027SBOG"
) -> pd.Series:
    """Reserves ($mn) / commercial bank assets ($bn) in percent, on the trading calendar."""
    macro = bundle.macro()[[reserves, bank_assets]]
    cal = bundle.calendar
    filled = macro.reindex(cal.union(macro.index)).ffill().reindex(cal)
    reserves_bn = filled[reserves] / 1000.0
    return 100.0 * reserves_bn / filled[bank_assets]


@signal("reserve_drain", example_params=_FAST)
def reserve_drain(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Change of reserves / bank assets (pp) over ``window`` sessions (default 252).

    Params: ``window`` (sessions, default 252 = the card's per-year drift), ``targets``
    (ETFs that all receive the same score; default every ETF in the bundle), and the FRED ids
    ``reserves`` (WRESBAL) and ``bank_assets`` (TLAACBW027SBOG).
    """
    ratio = reserve_ratio(
        bundle,
        str(params.get("reserves", "WRESBAL")),
        str(params.get("bank_assets", "TLAACBW027SBOG")),
    )
    drift = ratio - ratio.shift(int(params.get("window", 252)))
    trace.record("reserve_ratio", ratio.rename("reserve_ratio"))
    targets = [str(t).upper() for t in params.get("targets", bundle.etf().columns)]
    return pd.DataFrame({t: drift for t in targets}, index=drift.index)


__all__ = ["reserve_drain", "reserve_ratio"]
