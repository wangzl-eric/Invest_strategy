# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Triple-barrier labels and meta-labels for a long or a short side (AFML 3.1-3.6).

``SideBarrierLabeler`` extends ``strategies/labeling.py``'s ``TripleBarrierLabeler`` (subclassed, not copied; review
F5) with three things: an external past-only volatility, a barrier unit and a side. G49's ``walk.HorizonVolLabeler``
and ``walk.side_labels`` are the special case unit "horizon", symmetric barriers; G48's re-run checks the labels
come out bit for bit.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_research.backtests.strategies.labeling import TripleBarrierLabeler

BARRIER_MULT = 1.0  # G49: profit take and stop, in barrier units
UNITS = ("daily", "horizon")
COLUMNS = ["t1", "ret", "label", "pt", "sl"]


class SideBarrierLabeler(TripleBarrierLabeler):
    """``TripleBarrierLabeler`` with an external volatility, a barrier unit and a side.

    Unit "daily": a barrier sits ``mult`` x sigma_t from the entry price (AFML 3.1). Unit "horizon": ``mult`` x
    sigma_t x sqrt(H) (G49), about one H-session move; at a daily sigma of 1% and H 21 that is 4.6%.
    Side +1: profit take above at ``pt_mult``, stop below at ``sl_mult``. Side -1: profit take below at
    ``pt_mult``, stop above at ``sl_mult``; the base labeler runs with the two multipliers swapped, and ``label``
    (+1 profit take, -1 stop, 0 vertical) and ``ret`` are from the side's point of view, so asymmetric barriers stay
    right for shorts. ``sigma`` must be known at each entry close (data <= t0).
    """

    def __init__(
        self,
        horizon: int,
        sigma: pd.Series,
        side: int = 1,
        pt_mult: float = BARRIER_MULT,
        sl_mult: float = BARRIER_MULT,
        unit: str = "horizon",
    ) -> None:
        if side not in (1, -1):
            raise ValueError("side must be +1 or -1")
        if unit not in UNITS:
            raise ValueError(f"unit must be one of {UNITS}")
        upper, lower = (pt_mult, sl_mult) if side > 0 else (sl_mult, pt_mult)
        super().__init__(
            profit_take_mult=upper, stop_loss_mult=lower, vertical_barrier_days=horizon
        )
        self.side = side
        self.unit = unit
        self._sigma = sigma

    def get_daily_vol(self, close: pd.Series) -> pd.Series:
        sigma = self._sigma.reindex(close.index)
        if self.unit == "horizon":
            return sigma * np.sqrt(self.vertical_barrier_days)
        return sigma

    def label(
        self, close: pd.Series, events: pd.DatetimeIndex | None = None
    ) -> pd.DataFrame:
        out = super().label(close, events=events)
        if self.side < 0 and len(out):
            out = out.assign(label=-out["label"], ret=-out["ret"]).rename(
                columns={"pt": "sl", "sl": "pt"}
            )[COLUMNS]
        return out


def side_labels(
    close: pd.Series,
    sigma: pd.Series,
    events: pd.DatetimeIndex,
    side: np.ndarray,
    horizon: int,
    pt_mult: float = BARRIER_MULT,
    sl_mult: float = BARRIER_MULT,
    unit: str = "horizon",
) -> pd.DataFrame:
    """Triple-barrier labels and meta-labels for entries that each carry a side (AFML 3.6).

    Returns, indexed by ``events``: ``t1`` (first touch or the vertical barrier), ``held`` (sessions from entry
    to ``t1``), ``barrier`` (+1 profit take, -1 stop, 0 vertical, from the side's point of view), ``ret`` (the
    side's simple return to ``t1``), ``meta`` (1 when ``ret`` > 0: take the trade) and ``censored`` (no touch and
    fewer than ``horizon`` sessions left in the data, so no label yet).
    """
    close = close.dropna()
    events = pd.DatetimeIndex(events)
    side = np.asarray(side, float)
    if len(side) != len(events) or not np.isin(side, (1.0, -1.0)).all():
        raise ValueError("side needs one +1 or -1 per event")
    parts = []
    for s in (1, -1):
        m = side == s
        if m.any():
            got = SideBarrierLabeler(horizon, sigma, s, pt_mult, sl_mult, unit).label(
                close, events=events[m]
            )
            if len(got):
                parts.append(got)
    lab = (pd.concat(parts) if parts else pd.DataFrame(columns=COLUMNS)).reindex(events)
    p0 = close.index.get_indexer(events)
    p1 = close.index.get_indexer(pd.DatetimeIndex(lab["t1"]))
    barrier = lab["label"].to_numpy(float)
    censored = (barrier == 0) & (len(close) - 1 - p0 < horizon)
    ret = lab["ret"].to_numpy(float)
    return pd.DataFrame(
        {
            "t1": lab["t1"].to_numpy(),
            "held": p1 - p0,
            "barrier": barrier.astype(int),
            "ret": ret,
            "meta": (ret > 0).astype(int),
            "censored": censored,
        },
        index=events,
    )


__all__ = ["SideBarrierLabeler", "side_labels"]
