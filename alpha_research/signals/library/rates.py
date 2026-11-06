"""Treasury duration signals for Track C (EXECUTION_PLAN v2 Phase 4, 2026-10-28).

Two mechanisms, two cards (IDEA-049, IDEA-050), both on the duration ETF ladder:

* ``duration_carry_rolldown`` — the return a duration bucket earns if the curve does not
  move: carry ``y(M) − y(3m)`` plus roll-down ``D · (y(M) − y(M − 1))``, per unit of
  duration (Koijen, Moskowitz, Pedersen & Vrugt 2018, bond carry). The curve is the FRED
  constant-maturity knots, linearly interpolated in maturity.
* ``policy_path_priced_change`` — the policy change priced by a short-rate futures strip
  (the curve ``slope`` of ZQ / SR3, front → furthest month within a year), sign-flipped so
  that priced cuts score positive, broadcast to every duration bucket.

PIT: FRED values are keyed by availability date and futures features by settlement
availability; both are forward-filled onto the trading calendar for at most
``ffill_limit`` sessions, so a discontinued series goes NaN instead of stale. Every row t
uses rows <= t only. Scores are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

FFILL_LIMIT = 5


def _knots(
    bundle: SignalBundle, knots: Mapping[str, float], limit: int
) -> tuple[np.ndarray, pd.DataFrame]:
    """The curve knots (percent) on the trading calendar, columns sorted by tenor."""
    order = sorted(knots, key=lambda s: float(knots[s]))
    macro = bundle.macro().reindex(columns=order)
    curve = macro.reindex(bundle.calendar.union(macro.index)).ffill(limit=limit)
    curve = curve.reindex(bundle.calendar)
    return np.array([float(knots[s]) for s in order]), curve


def interp_yield(tenors: np.ndarray, curve: pd.DataFrame, tau: float) -> pd.Series:
    """Linear interpolation of the curve at maturity ``tau`` (flat beyond the end knots).

    A row with any knot missing is NaN: a partial curve would silently change what the
    interpolation means.
    """
    y = curve.to_numpy(dtype=float)
    j = int(np.clip(np.searchsorted(tenors, tau), 1, len(tenors) - 1))
    lo, hi = tenors[j - 1], tenors[j]
    w = float(np.clip((tau - lo) / (hi - lo), 0.0, 1.0))
    out = y[:, j - 1] * (1.0 - w) + y[:, j] * w
    out[np.isnan(y).any(axis=1)] = np.nan
    return pd.Series(out, index=curve.index)


def _mask_to_traded(scores: pd.DataFrame, bundle: SignalBundle) -> pd.DataFrame:
    """NaN where the ETF has no price yet (before inception)."""
    px = bundle.etf("tr_index").reindex(index=scores.index, columns=scores.columns)
    return scores.where(px.notna())


_CARRY_EXAMPLE = {
    "knots": {"DTB3": 0.25, "T10Y2Y": 10.0},
    "etfs": {"SPY": [2.0, 1.9], "TLT": [8.0, 7.0]},
}


@signal(
    "duration_carry_rolldown",
    inputs=("etf_bars", "fred"),
    example_params=_CARRY_EXAMPLE,
)
def duration_carry_rolldown(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """Carry + roll-down per unit of duration, per duration ETF (percent per year).

    ``etfs`` maps a ticker to ``[M, D]``: its representative maturity and modified
    duration in years (fund fact-sheet values, constant). For each bucket::

        carry    = y(M) − y(funding)          funding = the shortest knot (3m bill)
        rolldown = D · (y(M) − y(M − 1))      one year of rolling down an unchanged curve
        score    = (carry + rolldown) / D     the yield rise the bucket can absorb in a year

    With ``per_duration: false`` the score is the unscaled ``carry + rolldown``.
    """
    tenors, curve = _knots(
        bundle, params["knots"], params.get("ffill_limit", FFILL_LIMIT)
    )
    funding = interp_yield(tenors, curve, float(tenors[0]))
    trace.record("curve", curve)
    out, carry, rolldown = {}, {}, {}
    for ticker, (maturity, duration) in params["etfs"].items():
        y_m = interp_yield(tenors, curve, float(maturity))
        y_rolled = interp_yield(
            tenors, curve, max(float(maturity) - 1.0, float(tenors[0]))
        )
        carry[ticker] = y_m - funding
        rolldown[ticker] = float(duration) * (y_m - y_rolled)
        expected = carry[ticker] + rolldown[ticker]
        out[ticker] = (
            expected / float(duration) if params.get("per_duration", True) else expected
        )
    trace.record("carry", pd.DataFrame(carry))
    trace.record("rolldown", pd.DataFrame(rolldown))
    return _mask_to_traded(pd.DataFrame(out), bundle)


@signal(
    "policy_path_priced_change",
    inputs=("etf_bars", "futures_curve"),
    example_params={"root": "CL", "targets": ["SPY", "TLT"]},
)
def policy_path_priced_change(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """Minus the priced policy change of a short-rate futures strip, on every target ETF.

    For an IMM-index root (price = 100 − rate) the curve ``slope`` is the annualised log
    change of the price from the front to the furthest active month within a year, so
    ``slope > 0`` means hikes are priced. The score is ``−slope``: positive when the strip
    prices cuts (long duration), negative when it prices hikes.
    """
    root = params.get("root", "ZQ")
    field = params.get("field", "slope")
    limit = params.get("ffill_limit", FFILL_LIMIT)
    raw = bundle.curve(field)[root]
    path = raw.reindex(bundle.calendar.union(raw.index)).ffill(limit=limit)
    path = -path.reindex(bundle.calendar)
    trace.record("priced_path_change", path.rename(f"-{root}.{field}"))
    targets: Sequence[str] = params.get("targets") or list(
        bundle.etf("tr_index").columns
    )
    scores = pd.DataFrame({t: path for t in targets}, index=bundle.calendar)
    return _mask_to_traded(scores, bundle)


__all__ = ["duration_carry_rolldown", "interp_yield", "policy_path_priced_change"]
