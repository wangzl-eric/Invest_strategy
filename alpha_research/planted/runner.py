"""Weights-contract runner for a planted signal (UP-8; review only, never a pool strategy).

``build_weights(prices, macro, params)`` reads the planted score saved by the harness
(``params['score_path']``, a parquet in the run's sandbox) and returns the long-only book
the quick screen also reports, rebalanced on the last session of each month:

* ``time_series``: long-flat — equal weight in every listed ETF whose score is > 0;
* ``cross_sectional``: top ``top_frac`` of the listed ETFs by score, equal weight.

Weights are unshifted (the score of *t* sets the target of *t*); the review applies the
t+1-open execution. Rows between rebalances are NaN (hold).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_research.review.engine import rebalance_dates


def target_weights(
    scores: pd.DataFrame, scope: str, top_frac: float = 1 / 3
) -> pd.DataFrame:
    """Unit-gross long-only targets from scores (NaN score = not listed)."""
    listed = scores.notna()
    if scope == "time_series":
        pick = (scores > 0) & listed
    else:
        n = listed.sum(axis=1)
        k = np.maximum(1, np.floor(n * top_frac)).astype(int)
        rank = scores.rank(axis=1, ascending=False)
        pick = rank.le(k, axis=0) & listed
    w = pick.astype(float)
    gross = w.sum(axis=1)
    return w.div(gross.where(gross > 0), axis=0).fillna(0.0)


def build_weights(prices: pd.DataFrame, macro, params) -> pd.DataFrame:
    scores = pd.read_parquet(params["score_path"])
    scores.index = pd.DatetimeIndex(scores.index)
    scores = scores.reindex(index=prices.index, columns=prices.columns)
    targets = target_weights(
        scores, params["scope"], float(params.get("top_frac", 1 / 3))
    )
    rebal = rebalance_dates(prices.index, "monthly")
    out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
    out.loc[rebal] = targets.loc[rebal]
    return out


__all__ = ["build_weights", "target_weights"]
