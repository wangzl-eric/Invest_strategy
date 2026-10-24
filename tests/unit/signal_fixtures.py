"""Synthetic markets for the signal battery and screen tests (not a test module).

``market()`` builds a bundle whose ``futures_curve.carry`` frame holds, per
instrument, a *planted* score: the realised forward return of that instrument
plus noise. To a ``signal_fn`` it is just data known at *t* (the bundle says
so), which lets the tests check that the battery finds an edge that is there
and finds none in noise — without registering a look-ahead signal.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_research.signals.bundle import SignalBundle

TICKERS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]


def market(
    n: int = 1600, edge: float = 1.0, seed: int = 3, h: int = 21
) -> SignalBundle:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2008-01-02", periods=n)
    rets = rng.normal(0.0002, 0.01, (n, len(TICKERS)))
    close = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), idx, TICKERS)
    gap = pd.DataFrame(rng.normal(0, 0.002, (n, len(TICKERS))), idx, TICKERS)
    open_ = close.shift(1).bfill() * np.exp(gap)
    tr = close / close.iloc[0]
    # forward open-to-open return the battery labels: t+1 open -> t+1+h open
    fwd = open_.shift(-(1 + h)) / open_.shift(-1) - 1.0
    noise = pd.DataFrame(rng.normal(0, 0.05, (n, len(TICKERS))), idx, TICKERS)
    planted = (edge * fwd.fillna(0.0) + noise).where(fwd.notna())
    bars = {
        "open": open_,
        "high": np.maximum(open_, close) * 1.001,
        "low": np.minimum(open_, close) * 0.999,
        "close": close,
        "volume": close * 0 + 1e6,
        "ret_total": close.pct_change(),
        "tr_index": tr,
    }
    dtb3 = pd.DataFrame({"DTB3": 2.0}, index=idx)
    return SignalBundle(
        research_clock=idx[-1],
        data={
            "etf_bars": bars,
            "fred": {"value": dtb3},
            "futures_curve": {"carry": planted},
        },
    )


def planted_signal(bundle: SignalBundle, params) -> pd.DataFrame:
    """``signal_fn`` returning the planted score (scaled by ``params['sign']``)."""
    return bundle.curve("carry") * params.get("sign", 1.0)
