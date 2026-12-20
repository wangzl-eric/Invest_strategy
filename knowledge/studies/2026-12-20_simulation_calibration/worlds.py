# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A). Made-up markets only.
"""Made-up histories of 1969 to 1992: ``chances.py`` of G127 with every assumption open to change (plan_a.md section 2).

At the base values a history is the one ``chances.py`` makes from the same seed, number for number (``parity.py`` checks it).
Everything new draws from a second random stream, so a changed assumption leaves all other random numbers as they were.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping

import numpy as np
import pandas as pd
from scipy.signal import lfilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
G127 = ROOT / "alpha_research/research/strategies/base_book_1970_1992"


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


C = load_module("g127_chances", G127 / "chances.py")
B = C.B

BASE: Dict[str, float] = {
    "share": 0.75,
    "stocks_prem": 1.0,
    "treasury_prem": 1.0,
    "basket_prem": 1.0,
    "drift": 1.0,
    "half_life": 26.0,
    "own_drift": 1.0,
    "tail": 6.0,
    "clustering": 0.0,
    "stock_bond": 0.3,
    "stock_commodity": 0.0,
    "common": 0.06,
    "crisis": 0.0,
    "crash": 0.0,
    "regime": 0.0,
}
# Three ranges were widened by the rule of plan_a.md section 2 after measure.py (1993-2021): stock_bond from -0.30 to -0.45
# (measured -0.42), stock_commodity from 0.50 to 0.65 (0.61), common from 0.10 to 0.14 (0.132).
RANGE: Dict[str, tuple] = {
    "share": (0.5, 1.0),
    "stocks_prem": (0.5, 1.5),
    "treasury_prem": (0.0, 1.5),
    "basket_prem": (0.0, 1.5),
    "drift": (0.75, 1.25),
    "half_life": (13.0, 52.0),
    "own_drift": (0.5, 1.0),
    "tail": (4.0, 30.0),
    "clustering": (0.0, 0.5),
    "stock_bond": (-0.45, 0.6),
    "stock_commodity": (-0.3, 0.65),
    "common": (0.03, 0.14),
    "crisis": (0.0, 0.10),
    "crash": (0.0, 0.3),
    "regime": (0.0, 1.0),
}
CLUSTER_HALF_LIFE, CRISIS_STAY, CRISIS_VOL, CRISIS_CORR = 13, 8, 2.0, 0.6
CRASH_SIZE, REGIME_STAY = 0.12, 8 * 52
INDEX = pd.date_range(C.START, C.END, freq="W-FRI")
NAMES = list(C.MARKETS)
N, K, G = len(INDEX), 2 + 1 + len(C.GROUP) + len(NAMES), 3 + len(C.GROUP)
DT = 1.0 / B.WEEKS
LIVE = np.column_stack(
    [
        INDEX > pd.Timestamp(first) + pd.Timedelta(days=6)
        for first, _, _ in C.MARKETS.values()
    ]
)
ROLLS = np.column_stack(
    [
        ((np.arange(N) + 3 * i) % max(1, round(B.WEEKS / ch)) == 0).astype(float)
        for i, (_, ch, _) in enumerate(C.MARKETS.values())
    ]
)
OWN = np.array([own for _, _, own in C.MARKETS.values()])
COLUMN = np.array([3 + list(C.GROUP).index(C.group_of(m)) for m in NAMES])
GROUP_VOL = np.array([C.GROUP[C.group_of(m)] for m in NAMES])


def states(u: np.ndarray, first: np.ndarray, share: float, stay: float) -> np.ndarray:
    """Two-state chain from uniforms: True a ``share`` of the time, ``stay`` weeks at a stretch."""
    out = np.empty(u.shape, bool)
    out[0] = first < share
    leave, enter = 1 / stay, share / (1 - share) / stay if share < 1 else 1.0
    for s in range(1, len(u)):
        out[s] = np.where(out[s - 1], u[s] >= leave, u[s] < enter)
    return out


def history(seed: int, path: int, p: Mapping[str, float]) -> tuple:
    """(stocks and Treasury, the futures with NaN before their first week) of one history, weekly excess returns."""
    rng = np.random.default_rng([seed, path])
    phi = 0.5 ** (1.0 / p["half_life"])
    e = rng.standard_normal((N, K)) * np.sqrt(1 - phi**2)
    e[0] = rng.standard_normal(K)
    g = lfilter([1.0], [1.0, -phi], e, axis=0)
    z = rng.standard_normal((N, K))
    tail = p["tail"]
    shocks = z * np.sqrt((tail - 2) / rng.chisquare(tail, N))[:, None]

    more = np.random.default_rng([seed, path, 1])
    v, u_crisis, u_crash, u_regime = (
        more.standard_normal(N),
        more.random(N),
        more.random(N),
        more.random((N, 3)),
    )
    first_crisis, first_regime = more.random(), more.random(3)
    h2 = np.ones(N)
    if p["clustering"]:
        a, sd = 0.5 ** (1.0 / CLUSTER_HALF_LIFE), p["clustering"]
        w = v * np.sqrt(1 - a**2)
        w[0] = v[0]
        h2 *= np.exp(2 * (sd * lfilter([1.0], [1.0, -a], w) - sd**2))
    rho = np.full(N, p["stock_commodity"])
    if p["crisis"]:
        bad = states(u_crisis, first_crisis, p["crisis"], CRISIS_STAY)
        h2 *= np.where(bad, CRISIS_VOL**2, 1.0) / (
            1 + p["crisis"] * (CRISIS_VOL**2 - 1)
        )
        rho = np.where(bad, CRISIS_CORR, rho)
    shocks = shocks * np.sqrt(h2)[:, None]

    drift = p["share"] * p["drift"] * C.DRIFT * g * DT
    drift[:, G:] *= p["own_drift"]
    # Post hoc (2026-12-20, after the first G127 run): with `follow` the drifts and premia move with volatility, so the Sharpe ratio
    # on offer is the same in calm and wild weeks. Without it they are fixed in return, and a book sized by volatility gains by itself.
    level = np.sqrt(h2) if p.get("follow") else np.ones(N)
    drift *= level[:, None]
    noise = shocks * np.sqrt(DT)
    sb, sc = p["stock_bond"], p["stock_commodity"]
    bond = sb * (drift[:, 0] + noise[:, 0]) + np.sqrt(1 - sb**2) * (
        drift[:, 1] + noise[:, 1]
    )
    shared = (
        sc * drift[:, 0]
        + np.sqrt(1 - sc**2) * drift[:, 2]
        + rho * noise[:, 0]
        + np.sqrt(1 - rho**2) * noise[:, 2]
    )
    pays = np.ones((N, 3))
    if p["regime"]:
        pays = 2.0 * states(u_regime, first_regime, 0.5, REGIME_STAY)
    pays = pays * p["share"] * [p["stocks_prem"], p["treasury_prem"], p["basket_prem"]]
    pays = pays * (level / level.mean())[:, None]
    stocks = C.VOL["stocks"] * (
        drift[:, 0] + noise[:, 0] + pays[:, 0] * C.PREMIUM["stocks"] * DT
    )
    if p["crash"]:
        hit = u_crash < p["crash"] * DT
        stocks = stocks - CRASH_SIZE * hit + CRASH_SIZE * p["crash"] * DT
    treasury = C.VOL["treasury"] * (bond + pays[:, 1] * C.PREMIUM["treasury"] * DT)
    part = drift + noise
    r = (
        p["common"] * shared[:, None]
        + GROUP_VOL * part[:, COLUMN]
        + OWN * part[:, G:]
        + (pays[:, 2] * C.BASKET_RETURN * DT)[:, None]
    )
    return np.column_stack([stocks, treasury]), np.where(LIVE, r, np.nan)


def batch(seed: int, paths: Iterable[int], p: Mapping[str, float]) -> tuple:
    """Histories stacked on the first axis."""
    made = [history(seed, i, p) for i in paths]
    return np.stack([a for a, _ in made]), np.stack([m for _, m in made])


def weekly(assets: np.ndarray, markets: np.ndarray) -> Any:
    """One history as the frozen book's own input."""
    f = pd.DataFrame(markets, INDEX, NAMES)
    return B.Weekly(
        pd.DataFrame(assets, INDEX, ["stocks", "treasury"]),
        f,
        f.notna(),
        pd.DataFrame(ROLLS, INDEX, NAMES),
    )
