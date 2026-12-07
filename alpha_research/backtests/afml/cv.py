# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Purged cross-validation and yearly walk-forward refits for a pooled panel of labels (AFML 7.4, ch. 12).

Labels are rows of a DataFrame with integer session positions on a shared calendar ``cal``: ``p0`` (the event
close), ``pe`` (the entry; equal to ``p0`` unless entry is delayed), ``p1`` (the label end) and ``col`` (the ETF).
``purged_date_folds`` calls ``stats/cross_validation.py``'s ``purged_kfold_split`` unchanged, on whole dates.
G49's ``walk.purged_folds``, ``walk.year_start`` and ``walk.first_oos_year`` and G46's ``triage_g46.walk_forward``,
carried over unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.cross_validation import purged_kfold_split

from .model import MODELS, MetaModel
from .weights import average_uniqueness

EMBARGO = 21  # G49: sessions dropped after a test block, and between a label end and a refit's year start
N_FOLDS = 5
MIN_TRAIN = 2000  # G49: ended labels per primary before the first out-of-sample year


def purged_date_folds(
    train: pd.DataFrame,
    cal: pd.DatetimeIndex,
    n_folds: int = N_FOLDS,
    embargo: int = EMBARGO,
):
    """Purged k-fold on whole dates for a pooled panel (review F5): yields (train rows, test rows).

    One row per session of the span of ``train["p0"]``; a session's label end is the latest ``p1`` among its
    labels, so a training session is purged when any of its labels ends inside the test block. Folds split
    sessions, never one date's labels across folds. The embargo is ``embargo`` sessions: the fraction passed to
    ``purged_kfold_split`` is (embargo + 0.5) / sessions, which its int() turns back into exactly ``embargo``.
    """
    lo, hi = int(train["p0"].min()), int(train["p0"].max())
    sessions = pd.DatetimeIndex(cal[lo : hi + 1]).as_unit("ns")
    ends = train.groupby("p0")["p1"].max()
    t1 = pd.Series(
        pd.DatetimeIndex(cal[ends.to_numpy()]).as_unit("ns"),
        index=sessions[ends.index.to_numpy() - lo],
    )
    pct = (embargo + 0.5) / len(sessions)
    day = train["p0"].to_numpy() - lo
    for tr_idx, te_idx in purged_kfold_split(sessions, n_folds, pct, t1):
        yield np.flatnonzero(np.isin(day, tr_idx)), np.flatnonzero(np.isin(day, te_idx))


def year_start(cal: pd.DatetimeIndex, year: int) -> int:
    """Position of the first session of ``year`` in ``cal``."""
    return int(cal.searchsorted(pd.Timestamp(f"{year}-01-01")))


def first_oos_year(
    events: dict,
    cal: pd.DatetimeIndex,
    minimum: int = MIN_TRAIN,
    horizon: dict | None = None,
    embargo: int = EMBARGO,
):
    """First year before which every event table in ``horizon`` has ``minimum`` labels that must have ended.

    ``events`` maps a name to a table with ``p0``; ``horizon`` maps the same names to their vertical barrier.
    A label must have ended when ``p0`` + H falls before the year start less the embargo (counts only: no label
    is read). Returns (year or None, the yearly counts).
    """
    if not horizon:
        raise ValueError("horizon: one vertical barrier per event table")
    table = []
    for y in range(cal[0].year + 1, cal[-1].year + 1):
        cut = year_start(cal, y) - embargo
        n = {p: int((events[p]["p0"] + horizon[p] < cut).sum()) for p in horizon}
        table.append({"year": y, **n})
        if all(v >= minimum for v in n.values()):
            return y, table
    return None, table


def yearly_walk_forward(
    lab: pd.DataFrame,
    cal: pd.DatetimeIndex,
    features: list,
    y0: int,
    models: tuple = MODELS,
    embargo: int = EMBARGO,
) -> dict:
    """Out-of-sample probabilities by yearly refits on an expanding window (G46, G49).

    At each year start from ``y0``, every model is refitted on the labels that ended before the year start less
    ``embargo`` sessions, weighted by their average uniqueness over that training set (span entry ``pe`` to
    ``p1``, over its mean), and predicts the labels whose event close ``p0`` falls in that year. Labels before
    ``y0`` get no probability. Returns {model: probabilities, "n_train_first": training rows of the first refit}.
    """
    x = lab[features].to_numpy(float)
    y = lab["meta"].to_numpy(int)
    col, pe, p1 = (lab[c].to_numpy() for c in ("col", "pe", "p1"))
    year = pd.DatetimeIndex(cal[lab["p0"].to_numpy()]).year.to_numpy()
    out = {m: np.full(len(lab), np.nan) for m in models}
    n_train = []
    for yr in range(y0, cal[-1].year + 1):
        te = np.flatnonzero(year == yr)
        if not len(te):
            continue
        tr_i = np.flatnonzero(p1 < year_start(cal, yr) - embargo)
        u = average_uniqueness(col[tr_i], pe[tr_i], p1[tr_i])
        w = u / np.nanmean(u)
        for m in models:
            out[m][te] = MetaModel(m).fit(x[tr_i], y[tr_i], w).predict(x[te])
        n_train.append(len(tr_i))
    out["n_train_first"] = int(n_train[0]) if n_train else 0
    return out


__all__ = [
    "first_oos_year",
    "purged_date_folds",
    "year_start",
    "yearly_walk_forward",
]
