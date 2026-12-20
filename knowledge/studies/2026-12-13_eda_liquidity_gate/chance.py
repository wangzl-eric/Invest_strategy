# 2026-12-13: written by researcher etf-pairs-rv (goal G131), with the plan and before any data run.
"""How many squeezes would ordinary bad luck produce? No market data.

A definition of a squeeze is useless if calm markets meet it by coincidence. This module draws calm markets
(independent days, constant correlations, fat tails, no squeeze anywhere), applies a definition of eda_plan.md §5.2 and
counts the episodes.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/chance.py     # the table of plan §5.2

``checks.more_than_bad_luck`` calls :func:`chance_counts` again with the correlations and tails measured in each window.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

SEED = 20261213
H, VOL_WINDOW, MOVE_WINDOW, GAP, TARGET = 10, 63, 252, 21, 0.10
SLEEVES = ("stocks", "treasuries", "tips", "credit", "commodities")
#: Correlations of daily moves on ordinary days, written from memory as round numbers. ``gold`` enters D2 only.
NAMES = SLEEVES + ("dollar", "spread", "gold")
ORDINARY = {
    ("stocks", "treasuries"): -0.20,
    ("stocks", "credit"): 0.55,
    ("stocks", "commodities"): 0.30,
    ("treasuries", "tips"): 0.75,
    ("treasuries", "credit"): 0.40,
    ("treasuries", "commodities"): -0.10,
    ("tips", "credit"): 0.45,
    ("tips", "commodities"): 0.15,
    ("credit", "commodities"): 0.25,
    ("dollar", "stocks"): -0.30,
    ("dollar", "commodities"): -0.40,
    ("dollar", "credit"): -0.25,
    ("dollar", "tips"): -0.20,
    ("dollar", "treasuries"): -0.10,
    ("spread", "stocks"): -0.35,
    ("spread", "treasuries"): 0.35,
    ("spread", "credit"): -0.15,
    ("spread", "commodities"): -0.15,
    ("spread", "tips"): 0.15,
    ("spread", "dollar"): 0.10,
    ("gold", "treasuries"): 0.20,
    ("gold", "tips"): 0.35,
    ("gold", "credit"): 0.15,
    ("gold", "commodities"): 0.60,
    ("gold", "dollar"): -0.40,
    ("gold", "stocks"): 0.05,
}


@dataclass(frozen=True)
class Design:
    """D1 with its numbers; ``moves`` is the least rise of the dollar and the spread, in ordinary ten-session moves."""

    loss: float
    breadth: int
    moves: float


D1 = Design(loss=0.04, breadth=4, moves=1.0)


def ordinary_correlations() -> np.ndarray:
    out = np.eye(len(NAMES))
    for (a, b), value in ORDINARY.items():
        i, j = NAMES.index(a), NAMES.index(b)
        out[i, j] = out[j, i] = value
    return out


def episodes(days: np.ndarray, gap: int = GAP) -> int:
    """Squeeze days at most ``gap`` sessions apart are one episode."""
    pos = np.flatnonzero(days)
    return 0 if len(pos) == 0 else 1 + int((np.diff(pos) > gap).sum())


def _world(rng, root: np.ndarray, sessions: int, dof: float | None) -> np.ndarray:
    z = rng.standard_normal((sessions, root.shape[0])) @ root.T
    if dof:
        z *= np.sqrt((dof - 2) / rng.chisquare(dof, (sessions, 1)))
    return z


def forward_parts(z: np.ndarray, sleeves: int) -> tuple[np.ndarray, np.ndarray]:
    """Ten-session result of each sleeve in the mix sized at ``t``, and the ten-session moves of the other columns
    in ordinary moves. The mix: equal risk per sleeve and 10% a year, both on the last 63 sessions.
    """
    x = z[:, :sleeves]
    outer = np.einsum("ti,tj->tij", x, x)
    c2 = np.concatenate([np.zeros((1, sleeves, sleeves)), np.cumsum(outer, 0)])
    c1 = np.vstack([np.zeros(sleeves), np.cumsum(x, 0)])
    m = VOL_WINDOW
    mean = (c1[m:] - c1[:-m]) / m
    cov = (c2[m:] - c2[:-m]) / m - np.einsum("ti,tj->tij", mean, mean)
    unit = 1 / np.sqrt(np.einsum("tii->ti", cov))
    book = np.sqrt(np.einsum("ti,tij,tj->t", unit, cov, unit)) / sleeves
    size = TARGET / np.sqrt(252) / book
    total = np.vstack([np.zeros(z.shape[1]), np.cumsum(z, 0)])
    t = np.arange(MOVE_WINDOW - 1, len(z) - H)
    ahead = total[t + H + 1] - total[t + 1]
    k = t - (m - 1)
    return (
        ahead[:, :sleeves] * unit[k] / sleeves * size[k][:, None],
        ahead[:, sleeves:] / np.sqrt(H),
    )


def d1_days(parts: np.ndarray, others: np.ndarray, design: Design = D1) -> np.ndarray:
    """``others`` starts with the dollar and the spread."""
    return (
        (parts.sum(1) <= -design.loss)
        & ((parts < 0).sum(1) >= design.breadth)
        & (others[:, 0] >= design.moves)
        & (others[:, 1] >= design.moves)
    )


def chance_counts(
    corr: np.ndarray,
    years: float,
    design: Design = D1,
    dof: float | None = 4,
    sleeves: int = 5,
    runs: int = 1000,
    seed: int = SEED,
) -> np.ndarray:
    """Episodes per simulated calm history. Columns of ``corr``: the sleeves, the dollar, the spread."""
    rng = np.random.default_rng(seed)
    root = np.linalg.cholesky(corr)
    n = int(round(252 * years)) + MOVE_WINDOW + H
    return np.array(
        [
            episodes(
                d1_days(*forward_parts(_world(rng, root, n, dof), sleeves), design)
            )
            for _ in range(runs)
        ]
    )


def d2_counts(years: float, runs: int = 1000, seed: int = SEED) -> np.ndarray:
    """D2 as proposed: SPY, IEF, GLD and the credit funds all down, the dollar up, no size."""
    rng = np.random.default_rng(seed)
    root = np.linalg.cholesky(ordinary_correlations())
    n = int(round(252 * years)) + MOVE_WINDOW + H
    out = []
    for _ in range(runs):
        parts, other = forward_parts(_world(rng, root, n, 4), 5)
        down = (parts[:, [0, 1, 3]] < 0).all(1) & (other[:, 2] < 0)
        out.append(episodes(down & (other[:, 0] > 0)))
    return np.array(out)


def describe(counts: Sequence[int]) -> str:
    low, high = np.percentile(counts, [10, 90])
    return f"{np.mean(counts):5.1f}  (80% range {low:.0f} to {high:.0f})"


def main() -> None:
    corr = ordinary_correlations()[:7, :7]
    rows = {
        "D1, 3% loss, only the signs of dollar and spread": Design(0.03, 4, 0.0),
        "D1, 5% loss, only the signs": Design(0.05, 4, 0.0),
        "D1 as written (4% loss, one ordinary move each)": D1,
    }
    print(
        f"{'D2 as proposed, no size':52s} 14 years {describe(d2_counts(14))}   "
        f"3.75 years {describe(d2_counts(3.75))}"
    )
    for name, design in rows.items():
        print(
            f"{name:52s} 14 years {describe(chance_counts(corr, 14, design))}   "
            f"3.75 years {describe(chance_counts(corr, 3.75, design))}"
        )


if __name__ == "__main__":
    main()
