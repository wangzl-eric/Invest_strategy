# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Side-matched nulls for a take-or-skip gate (G46 rule 2).

A gate that keeps more longs than shorts earns the long drift whatever its skill. The nulls below keep each
ETF x side's keep count, so the long share is the same in every draw and only the timing of the keeps is random.
G46's ``triage_g46.Rotation`` and G49's ``walk.shuffle_within``, carried over unchanged.
"""

from __future__ import annotations

import numpy as np


class SideRotation:
    """Rotation null: each group's keep flags, in time order, rotated by round(u n) places, one u per draw.

    ``group`` holds non-negative integers (for example ETF x 2 + is_long). The rotation keeps the order of the
    flags inside a group, so a gate's clustering in time survives; the keep count of every group is asserted
    unchanged. Intuition: a group with 50 trades and 35 keeps still has 35 keeps after any draw.
    """

    def __init__(self, group: np.ndarray, when: np.ndarray):
        self.group = group
        self.idx = np.lexsort((when, group))
        g = group[self.idx]
        starts = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
        sizes = np.diff(np.r_[starts, len(g)])
        self.n_of = np.repeat(sizes, sizes)
        self.start_of = np.repeat(starts, sizes)
        self.rank = np.arange(len(g)) - self.start_of

    def draw(self, keep: np.ndarray, u: float) -> np.ndarray:
        shift = np.rint(u * self.n_of).astype(int) % self.n_of
        src = self.idx[self.start_of + (self.rank - shift) % self.n_of]
        out = np.empty_like(keep)
        out[self.idx] = keep[src]
        assert np.array_equal(
            np.bincount(self.group, out.astype(float)),
            np.bincount(self.group, keep.astype(float)),
        ), "the rotation changed a keep share"
        return out


def shuffle_within(value: np.ndarray, group: np.ndarray, rng) -> np.ndarray:
    """Permute values inside each group: every group keeps its own keep share or its own sizes."""
    slots = np.argsort(group, kind="stable")
    picks = np.lexsort((rng.random(len(group)), group))
    out = np.empty_like(value)
    out[slots] = value[picks]
    return out


__all__ = ["SideRotation", "shuffle_within"]
