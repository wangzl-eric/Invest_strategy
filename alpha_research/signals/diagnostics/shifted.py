"""Shifted-window reruns of a screen (UP-23, DX43 §3.3).

The same spec, the same scores and labels, judged on five sub-windows of its own
history: the start moved later by 1, 2 and 3 years, and the end moved earlier by 1
and 2 years. Each window gets the screen's own test (mean daily gate IC, Newey-West
t with lag = h, one-sided p).

The scores are computed once over the full history and only the IC series is cut, so
nothing is re-fitted and the spec hash (which includes ``start``) never changes: the
reruns are diagnostics of the recorded trial, logged in ``signal_diagnostics``, never
new trials (owner decision, DX43).
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.signals.evaluate import hac_mean_test

START_SHIFTS_YEARS = (1, 2, 3)
END_SHIFTS_YEARS = (1, 2)


def shifted_windows(ic: pd.Series, horizon: int) -> Dict[str, Any]:
    """The full-window test and the five shifted ones; see the module docstring."""
    ic = ic.dropna()
    if ic.empty:
        return {"available": False, "reason": "empty IC series"}
    h = int(horizon)
    first, last = ic.index.min(), ic.index.max()
    full = hac_mean_test(ic, lag=h)
    windows: List[Dict[str, Any]] = []
    variants = [
        (f"start +{k}y", first + pd.DateOffset(years=k), last)
        for k in START_SHIFTS_YEARS
    ]
    variants += [
        (f"end -{k}y", first, last - pd.DateOffset(years=k)) for k in END_SHIFTS_YEARS
    ]
    for name, a, b in variants:
        test = hac_mean_test(ic.loc[a:b], lag=h)
        windows.append(
            {
                "variant": name,
                "start": str(pd.Timestamp(a).date()),
                "end": str(pd.Timestamp(b).date()),
                **test,
            }
        )
    sign = np.sign(full["mean"]) if full["mean"] is not None else 0.0
    usable = [w for w in windows if w["mean"] is not None]
    same = sum(1 for w in usable if np.sign(w["mean"]) == sign and sign != 0)
    tvals = [w["tstat"] for w in usable if w["tstat"] is not None]
    return {
        "available": True,
        "horizon": h,
        "full": {"start": str(first.date()), "end": str(last.date()), **full},
        "windows": windows,
        "n_same_sign": int(same),
        "n_windows": len(usable),
        "tstat_min": float(min(tvals)) if tvals else None,
        "tstat_max": float(max(tvals)) if tvals else None,
    }


__all__ = ["END_SHIFTS_YEARS", "START_SHIFTS_YEARS", "shifted_windows"]
