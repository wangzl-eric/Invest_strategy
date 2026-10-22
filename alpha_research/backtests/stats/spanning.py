"""Spanning-alpha test (EXECUTION_PLAN v2 gate): does a strategy add return
beyond what existing streams already span?

Regress the candidate's daily excess returns on regressors (benchmark, the
equal-weight baseline of its universe, every active pool stream) with
Newey-West (HAC) standard errors; the intercept is the alpha the pool cannot
replicate with static weights.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

MIN_OBS = 60


def newey_west_lags(n: int) -> int:
    """Newey-West (1994) rule of thumb: floor(4 (n/100)^(2/9))."""
    return max(1, int(np.floor(4 * (n / 100.0) ** (2.0 / 9.0))))


def spanning_alpha(
    returns: pd.Series,
    regressors: Dict[str, pd.Series],
    nw_lags: Optional[int] = None,
    periods_per_year: int = 252,
) -> Dict[str, Any]:
    """OLS of ``returns`` on ``regressors`` + constant, HAC t-stat on alpha.

    Returns ``available=False`` with no regressors or too few overlapping days.
    """
    import statsmodels.api as sm

    if not regressors:
        return {"available": False, "reason": "no regressors"}
    frame = pd.concat({"y": returns, **regressors}, axis=1).dropna()
    if len(frame) < MIN_OBS:
        return {"available": False, "reason": f"only {len(frame)} overlapping days"}
    y = frame["y"]
    X = sm.add_constant(frame.drop(columns="y"), has_constant="add")
    lags = nw_lags if nw_lags is not None else newey_west_lags(len(frame))
    fit = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {
        "available": True,
        "alpha_daily": float(fit.params["const"]),
        "alpha_annual": float(fit.params["const"] * periods_per_year),
        "alpha_tstat": float(fit.tvalues["const"]),
        "betas": {k: float(v) for k, v in fit.params.drop("const").items()},
        "r2": float(fit.rsquared),
        "n_obs": int(len(frame)),
        "nw_lags": int(lags),
        "regressors": list(regressors),
    }


__all__ = ["spanning_alpha", "newey_west_lags", "MIN_OBS"]
