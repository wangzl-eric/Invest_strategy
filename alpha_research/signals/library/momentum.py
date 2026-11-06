"""Momentum signals on the ETF lake's total-return index."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.features.price import realized_vol, trailing_return, xs_rank
from alpha_research.signals.registry import signal

_FAST = {"lookback": 60, "skip": 5, "vol_window": 20}


@signal("tsmom_12_1", example_params=_FAST)
def tsmom_12_1(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Time-series momentum: the 12-1 total return over its realised vol.

    Moskowitz, Ooi & Pedersen (2012) trade the sign of the trailing 12-month
    return scaled by inverse volatility; the continuous score keeps the
    magnitude: ``r(t-252, t-21) / sigma_63(t)``. ``kind: direction`` manifests
    can use ``sign_only: true``. Scores are unshifted (known after the close of t).
    """
    tr = bundle.etf("tr_index")
    mom = trailing_return(tr, params.get("lookback", 252), params.get("skip", 21))
    vol = realized_vol(tr, params.get("vol_window", 63))
    score = mom / vol.where(vol > 0)
    trace.record("momentum_12_1", mom)
    trace.record("realized_vol", vol)
    return np.sign(score) if params.get("sign_only", False) else score


@signal("xsmom_12_1", example_params={"lookback": 60, "skip": 5})
def xsmom_12_1(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Cross-sectional 12-1 momentum: the centred rank of the trailing return."""
    tr = bundle.etf("tr_index")
    mom = trailing_return(tr, params.get("lookback", 252), params.get("skip", 21))
    return xs_rank(mom)
