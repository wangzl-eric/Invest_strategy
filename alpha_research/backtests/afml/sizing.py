# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Bet size from a predicted probability (AFML 10.3) and take-or-skip cutoffs on it.

G49's ``walk.bet_size`` and G46's ``triage_g46.quantile_keep`` and ``triage_g46.past_keep``, carried over unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

Q_KEEP = 0.70  # G46: keep share per ETF x side
WARM = 20  # G46: earlier probabilities a group needs before its own cutoff is used


def bet_size(p: np.ndarray) -> np.ndarray:
    """AFML 10.3 for a take-or-skip meta-label: 2 N(z) - 1 with z = (p - 0.5) / sqrt(p (1 - p)), floored at 0, so
    the side is never flipped. Intuition: p 0.55 gives z 0.10 and a size of 0.08; p 0.70 gives 0.34.
    """
    q = np.clip(p, 1e-6, 1 - 1e-6)
    z = (q - 0.5) / np.sqrt(q * (1 - q))
    return np.maximum(2 * norm.cdf(z) - 1, 0.0)


def quantile_keep(
    value: np.ndarray, group: np.ndarray, q: float = Q_KEEP
) -> np.ndarray:
    """Keep a trade when its value is at or above the (1 - q) quantile of its group over the whole window.

    This cutoff sees the whole window, so it is a read, not a rule a trader could follow; ``past_quantile_keep``
    is the tradable one."""
    thr = pd.Series(value).groupby(group).quantile(1 - q)
    return value >= thr.reindex(group).to_numpy()


def past_quantile_keep(
    p: np.ndarray,
    group: np.ndarray,
    side: np.ndarray,
    when: np.ndarray,
    q: float = Q_KEEP,
    warm: int = WARM,
) -> np.ndarray:
    """Past-only cutoff: take a trade when ``p`` is at or above the (1 - q) quantile of the earlier ``p`` of its
    group (trades at strictly earlier ``when``; at most one trade per group and time).

    Warm-up: with fewer than ``warm`` earlier ones in the group, the same quantile of the earlier ``p`` of the same
    side across all groups is used; with fewer than ``warm`` there too, the trade is taken. Intuition: at q 0.7 a
    trade needs a probability above the 30th percentile of what its ETF and side saw before, so about 70% pass.
    """
    df = pd.DataFrame(
        {"p": p, "g": group, "s": side, "t": when, "i": np.arange(len(p))}
    )
    df = df.sort_values(["t", "g"], kind="stable").reset_index(drop=True)
    own = df.groupby("g", sort=False)["p"].transform(
        lambda x: x.expanding().quantile(1 - q).shift(1)
    )
    n_own = df.groupby("g", sort=False).cumcount().to_numpy()
    cut = np.where(n_own >= warm, own.to_numpy(), np.nan)
    t_all, s_all, p_all = df["t"].to_numpy(), df["s"].to_numpy(), df["p"]
    for s in (1, -1):
        m = np.flatnonzero(s_all == s)
        if not len(m):
            continue
        qi = p_all.iloc[m].expanding().quantile(1 - q).to_numpy()
        before = np.searchsorted(
            t_all[m], t_all[m], side="left"
        )  # same-side trades on strictly earlier times
        pooled = np.where(before >= warm, qi[np.maximum(before - 1, 0)], np.nan)
        cut[m] = np.where(np.isnan(cut[m]), pooled, cut[m])
    keep = np.empty(len(p), bool)
    keep[df["i"].to_numpy()] = df["p"].to_numpy() >= np.nan_to_num(cut, nan=-np.inf)
    return keep


__all__ = ["bet_size", "past_quantile_keep", "quantile_keep"]
