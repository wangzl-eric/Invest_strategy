# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Label concurrency, average uniqueness and the sequential bootstrap (AFML ch. 4).

A label spans the bars (start, end]: it earns the returns of bars start + 1 to end. Labels in different groups
(ETFs) never overlap. ``average_uniqueness`` is G46's ``triage_g46.uniqueness_fast`` (equal to G49's
``walk.uniqueness`` up to summation order), carried over unchanged. The sequential bootstrap is new.

Fixed-horizon special case: with one label per bar and a fixed horizon H, every label away from the series ends
overlaps H - 1 others on each of its bars, so its uniqueness is 1/H. That is the 1/H factor of the daily-timing EDA's
weight (``knowledge/studies/2026-12-03_eda_etf_daily_timing/pipeline.py``); a unit test checks it.
"""

from __future__ import annotations

import numpy as np
from scipy import sparse


def concurrency(
    start: np.ndarray, end: np.ndarray, length: int | None = None
) -> np.ndarray:
    """Number of labels of one series whose span (start, end] covers each bar 0 .. length - 1 (AFML 4.3)."""
    start = np.asarray(start, int)
    end = np.asarray(end, int)
    n = int(end.max()) + 1 if length is None else int(length)
    size = max(n, int(end.max()) + 1) + 1
    diff = np.bincount(start + 1, minlength=size) - np.bincount(end + 1, minlength=size)
    return np.cumsum(diff)[:n]


def average_uniqueness(
    group: np.ndarray, start: np.ndarray, end: np.ndarray
) -> np.ndarray:
    """Average uniqueness of each label (AFML 4.4): the mean of 1 / concurrency over the bars of its span.

    Concurrency is counted among the given labels of the same group. Difference arrays and prefix sums: one pass
    per group. Intuition: a 21-session label that shares every bar with exactly one other label has uniqueness 0.5,
    so it counts as half an independent observation.
    """
    out = np.full(len(start), np.nan)
    for c in np.unique(group):
        i = np.flatnonzero(group == c)
        lo = int(start[i].min())
        a = start[i] - lo + 1  # first bar of the span (start, end]
        b = end[i] - lo  # last bar
        size = int(b.max()) + 2
        conc = np.cumsum(
            np.bincount(a, minlength=size) - np.bincount(b + 1, minlength=size)
        )[: size - 1]
        inv = np.where(conc > 0, 1.0 / np.where(conc > 0, conc, 1), 0.0)
        pre = np.r_[0.0, np.cumsum(inv)]
        span = b - a + 1
        ok = span > 0
        out[i[ok]] = (pre[b[ok] + 1] - pre[a[ok]]) / span[ok]
    return out


def indicator_matrix(
    start: np.ndarray, end: np.ndarray, group: np.ndarray | None = None
) -> sparse.csc_matrix:
    """Bars x labels, 1 where a label's span (start, end] covers the bar (AFML 4.5.3).

    Each group gets its own block of bars, so labels of different groups never share a row. Every span must hold
    at least one bar.
    """
    start = np.asarray(start, int)
    end = np.asarray(end, int)
    n_bars = end - start
    if (n_bars <= 0).any():
        raise ValueError("every label needs end > start")
    group = np.zeros(len(start), int) if group is None else np.asarray(group)
    _, g = np.unique(group, return_inverse=True)
    n_g = int(g.max()) + 1
    first = np.full(n_g, np.iinfo(np.int64).max)
    last = np.full(n_g, np.iinfo(np.int64).min)
    np.minimum.at(first, g, start + 1)
    np.maximum.at(last, g, end)
    width = last - first + 1
    offset = np.r_[0, np.cumsum(width)[:-1]]
    row0 = offset[g] + start + 1 - first[g]
    within = np.arange(int(n_bars.sum())) - np.repeat(
        np.cumsum(n_bars) - n_bars, n_bars
    )
    rows = np.repeat(row0, n_bars) + within
    cols = np.repeat(np.arange(len(start)), n_bars)
    return sparse.csc_matrix(
        (np.ones(len(rows)), (rows, cols)), shape=(int(width.sum()), len(start))
    )


def bootstrap_probabilities(ind: sparse.spmatrix, drawn: np.ndarray) -> np.ndarray:
    """Probability of drawing each label next, given ``drawn``: the concurrency of the draws so far per bar.

    A label's average uniqueness if drawn next is the mean over its bars of 1 / (drawn_t + 1); the probabilities
    are these over their sum (AFML 4.5.3).
    """
    span = np.asarray(ind.sum(axis=0)).ravel()
    u = np.asarray(ind.T @ (1.0 / (np.asarray(drawn, float) + 1.0))).ravel() / span
    return u / u.sum()


def sequential_bootstrap(
    start: np.ndarray,
    end: np.ndarray,
    size: int | None = None,
    rng=None,
    group: np.ndarray | None = None,
) -> np.ndarray:
    """Sequential bootstrap (AFML 4.5): draw labels with replacement, each draw favouring labels that overlap
    little with the ones already drawn. Returns the drawn label indices (``size`` draws, default one per label).

    Intuition: in AFML's three-label example, after the middle label is drawn the next draw takes the first,
    middle and last label with probabilities 5/14, 3/14 and 6/14, against 1/3 each in a standard bootstrap.
    """
    ind = indicator_matrix(start, end, group)
    n = ind.shape[1]
    size = n if size is None else int(size)
    rng = np.random.default_rng(rng)
    drawn = np.zeros(ind.shape[0])
    picks = np.empty(size, int)
    for k in range(size):
        j = int(rng.choice(n, p=bootstrap_probabilities(ind, drawn)))
        picks[k] = j
        drawn += ind[:, j].toarray().ravel()
    return picks


__all__ = [
    "average_uniqueness",
    "bootstrap_probabilities",
    "concurrency",
    "indicator_matrix",
    "sequential_bootstrap",
]
