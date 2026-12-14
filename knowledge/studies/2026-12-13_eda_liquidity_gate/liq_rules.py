# 2026-12-13: written by researcher etf-pairs-rv (goal G131) on the plan committed in 2db358b8 / 3711ce4f, before any data run.
"""The fixed definitions of eda_plan.md §5 as plain functions. Nothing here loads data.

The mix (§5.1) → squeeze days (§5.2) → squeezes and their falls (§5.3) → indicators and readings (§5.4) → gates (§5.5)
→ caught in time, and luck (§5.8) → power (§6). Tested on made-up data in ``tests/unit/test_eda_idea093.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np
import pandas as pd
from scipy import stats

H, VOL, MOVE, MIN_MOVE, GAP, MIN_RANK = 10, 63, 252, 126, 21, 126
TARGET, YEAR = 0.10, 252
LOSS, MOVES = 0.04, 1.0  # D1: least loss of the mix; least rise in ordinary moves
SLEEVES = {
    "stocks": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "treasuries": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodities": ["GLD", "SLV", "USO", "DBA", "GSG"],
}
UNIVERSE = [x for names in SLEEVES.values() for x in names]
FUNDS = ["LQD", "HYG", "EMB", "TIP"]  # sign 4: the funds' own liquidity
DURATION = {
    "LQD": 8.5,
    "HYG": 4.0,
    "EMB": 7.0,
    "TIP": 6.5,
    "IEF": 7.5,
}  # years, plan §2
CREDIT = ["LQD", "HYG", "EMB"]
SIGNS = {
    "protection": ["vix_curve"],
    "dollars": ["dollar", "bills"],
    "credit": ["baa", "credit_funds"],
    "fund_liquidity": ["impact", "range_spread", "volume"],
    "safe_assets": ["breadth", "failed_hedges", "tips"],
}
INDICATORS = [x for names in SIGNS.values() for x in names]
OUT_AT, BACK_AT = 0.80, 0.50
OLD_SLEEVES = {
    "stocks": ["SP500"],
    "treasuries": ["US5", "US10", "US20"],
    "credit": ["BAA20"],
    "commodities": ["GOLD", "COPPER", "CRUDE_W"],
}
OLD_OUT_VIX = 0.90


# --------------------------------------------------------------------------------- §5.1 the mix
def rolling_cov(x: np.ndarray, m: int = VOL) -> tuple[np.ndarray, np.ndarray]:
    """Covariance of the last ``m`` rows at each row, and which columns have all ``m`` values there."""
    t, n = x.shape
    ok = ~np.isnan(x)
    z = np.where(ok, x, 0.0)
    c1 = np.vstack([np.zeros(n), np.cumsum(z, 0)])
    c2 = np.concatenate(
        [np.zeros((1, n, n)), np.cumsum(np.einsum("ti,tj->tij", z, z), 0)]
    )
    cn = np.vstack([np.zeros(n), np.cumsum(ok, 0)])
    cov = np.full((t, n, n), np.nan)
    full = np.zeros((t, n), bool)
    if t >= m:
        mean = (c1[m:] - c1[:-m]) / m
        cov[m - 1 :] = (
            (c2[m:] - c2[:-m]) / m - np.einsum("ti,tj->tij", mean, mean)
        ) * (m / (m - 1))
        full[m - 1 :] = (cn[m:] - cn[:-m]) == m
    return cov, full


def mix_weights(ex: pd.DataFrame, sleeves: Mapping[str, Sequence[str]]) -> pd.DataFrame:
    """Weights decided at each close: one over volatility inside a sleeve, equal risk per sleeve, 10% a year in all.

    A row is blank until every sleeve has a member with 63 sessions of returns."""
    cols = [c for names in sleeves.values() for c in names]
    x = ex[cols].to_numpy(float)
    groups = [np.array([cols.index(c) for c in names]) for names in sleeves.values()]
    cov, full = rolling_cov(x)
    out = np.full(x.shape, np.nan)
    daily = TARGET / np.sqrt(YEAR)
    for t in range(VOL - 1, len(x)):
        live = full[t] & (np.diagonal(cov[t]) > 0)
        if not all(live[g].any() for g in groups):
            continue
        u = np.zeros(len(cols))
        c = np.where(np.outer(live, live), cov[t], 0.0)
        u[live] = 1 / np.sqrt(np.diagonal(cov[t])[live])
        for g in groups:
            u[g] /= np.sqrt(u[g] @ c[np.ix_(g, g)] @ u[g])
        out[t] = u * daily / np.sqrt(u @ c @ u)
    return pd.DataFrame(out, index=ex.index, columns=cols)


def growth(ex: pd.DataFrame | pd.Series):
    """Value over cash of one unit held since the start; blank before the first return."""
    return (1 + ex).where(ex.notna()).cumprod()


def ahead(level: pd.DataFrame | pd.Series, h: int = H):
    """Change over the next ``h`` sessions, bought at this close and held."""
    return level.shift(-h) / level - 1


def sleeve_results(
    w: pd.DataFrame, ex: pd.DataFrame, sleeves: Mapping[str, Sequence[str]], h: int = H
) -> pd.DataFrame:
    """Result of each sleeve of the mix over the next ``h`` sessions, sized at this close and held."""
    parts = w * ahead(growth(ex[w.columns]), h)
    out = pd.DataFrame(
        {k: parts[list(v)].sum(axis=1, min_count=1) for k, v in sleeves.items()}
    )
    gone = (
        ((w.abs() > 0) & parts.isna()).any(axis=1)
        | w.isna().all(axis=1)
        | out.isna().any(axis=1)
    )
    return out.mask(gone)


# --------------------------------------------------------------------------------- §5.2 squeeze days
def ordinary_move(
    values: pd.Series, *, log: bool, start: str = "1993-01-01"
) -> pd.Series:
    """One ordinary ten-session move: standard deviation of the last 252 daily changes (at least 126) × √10.

    ``values`` sit on the days they describe, without gaps filled."""
    v = values.dropna().loc[start:]
    d = (np.log(v) if log else v).diff()
    return d.rolling(MOVE, min_periods=MIN_MOVE).std() * np.sqrt(H)


def on_sessions(values: pd.Series, days: pd.DatetimeIndex) -> pd.Series:
    """The last value that describes each session or an earlier day. For outcomes only, never for a signal."""
    v = values.dropna()
    return v.reindex(v.index.union(days)).ffill().reindex(days)


def d1_days(
    parts: pd.DataFrame,
    dollar: pd.Series,
    dollar_move: pd.Series,
    spread: pd.Series,
    spread_move: pd.Series,
    breadth: int,
    loss: float = LOSS,
    moves: float = MOVES,
) -> pd.Series:
    """Squeeze days by D1. ``dollar`` and ``spread`` are the changes over the next ten sessions."""
    return (
        (parts.sum(axis=1, skipna=False) <= -loss)
        & ((parts < 0).sum(axis=1) >= breadth)
        & (dollar >= moves * dollar_move)
        & (spread >= moves * spread_move)
    )


def d2_days(ex: pd.DataFrame, dollar: pd.Series) -> pd.Series:
    """The lead's proposal: SPY, IEF, GLD and the credit funds all below cash, the dollar up. No size."""
    a = ahead(growth(ex))
    down = (a[["SPY", "IEF", "GLD"]] < 0).all(axis=1) & (a[CREDIT].mean(axis=1) < 0)
    return down & (dollar > 0)


# --------------------------------------------------------------------------------- §5.3 squeezes and falls
def squeezes(days: pd.Series, gap: int = GAP) -> list[tuple[int, int]]:
    """First and last row of each squeeze: squeeze days at most ``gap`` sessions apart belong together."""
    pos = np.flatnonzero(days.to_numpy(bool))
    if not len(pos):
        return []
    return [
        (int(b[0]), int(b[-1]))
        for b in np.split(pos, np.flatnonzero(np.diff(pos) > gap) + 1)
    ]


@dataclass(frozen=True)
class Fall:
    """The mix bought at the close of ``first`` and held. ``in_time``: rows with at least half of the fall ahead."""

    first: int
    last: int
    low: int
    depth: float
    in_time: np.ndarray


def fall_of(
    first: int, last: int, w: pd.DataFrame, level: pd.DataFrame, h: int = H
) -> Fall:
    end = min(last + h, len(level) - 1)
    lv = level[w.columns].to_numpy(float)
    unit = w.to_numpy(float)[first]
    held = unit != 0
    path = 1 + ((lv[first : end + 1, held] / lv[first, held] - 1) * unit[held]).sum(1)
    k = int(np.argmin(path))
    depth = float(path[0] - path[k])
    rows = first + np.flatnonzero(path[:k] - path[k] >= 0.5 * depth)
    return Fall(first, last, first + k, depth, rows)


def all_falls(days: pd.Series, w: pd.DataFrame, level: pd.DataFrame) -> list[Fall]:
    return [fall_of(a, b, w, level) for a, b in squeezes(days)]


# --------------------------------------------------------------------------------- §5.4 indicators and readings
def percentile_so_far(
    x: pd.Series, least: int = MIN_RANK, start: str = "1993-01-01"
) -> pd.Series:
    """Percentile of each value among its own earlier values (ties count half), from the ``least``-th on."""
    v = x.dropna().loc[start:]
    a = v.to_numpy(float)
    out = np.full(len(a), np.nan)
    if len(a) > least:
        order = np.sort(np.unique(a))
        slot = np.searchsorted(order, a)
        tree = np.zeros(len(order) + 1)
        equal = np.zeros(len(order))

        def below(i: int) -> float:
            s = 0.0
            while i > 0:
                s += tree[i]
                i -= i & -i
            return s

        for t, k in enumerate(slot):
            if t >= least:
                out[t] = (below(k) + 0.5 * equal[k]) / t
            equal[k] += 1
            i = k + 1
            while i <= len(order):
                tree[i] += 1
                i += i & -i
    return pd.Series(out, index=v.index).reindex(x.index)


def before_the_ten(x: pd.DataFrame, how: str) -> pd.DataFrame:
    """Median or mean of the 63 sessions before the last ten."""
    r = x.shift(H).rolling(VOL, min_periods=VOL)
    return r.median() if how == "median" else r.mean()


def range_spread(
    high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame
) -> pd.DataFrame:
    """High-low spread estimate of Corwin and Schultz (2012) from each pair of days, as a share of the price.

    A gap over night is taken out first; negative two-day estimates are set to zero, as the paper does.
    """
    prev = close.shift(1)
    up = (low - prev).clip(lower=0)
    down = (prev - high).clip(lower=0)
    hi, lo = high - up + down, low - up + down
    h0, l0 = high.shift(1), low.shift(1)
    beta = np.log(hi / lo) ** 2 + np.log(h0 / l0) ** 2
    top = np.maximum(hi, h0)
    bottom = np.minimum(lo, l0)
    gamma = np.log(top / bottom) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
    return s.clip(lower=0).where(beta.notna())


def fund_indicators(
    panel: Mapping[str, pd.DataFrame], funds: Sequence[str] = FUNDS
) -> dict[str, pd.DataFrame]:
    """Sign 4, one column per fund: price impact, range-based spread, volume."""
    f = list(funds)
    dollars = (panel["close"][f] * panel["volume"][f]).where(lambda d: d > 0)
    impact = panel["ret"][f].abs() / dollars
    spread = range_spread(panel["high"][f], panel["low"][f], panel["close"][f])
    ten = dict(min_periods=H)
    return {
        "impact": impact.rolling(H, **ten).mean() / before_the_ten(impact, "median"),
        "range_spread": spread.rolling(H, **ten).mean()
        - before_the_ten(spread, "mean"),
        "volume": dollars.rolling(H, **ten).mean() / before_the_ten(dollars, "median"),
    }


def failed_hedges(ex: pd.DataFrame, stocks: str, hedges: Sequence[str]) -> pd.Series:
    """Minus the mean return of the hedges, in units of own volatility, on the stock market's down days of the
    last 21 sessions."""
    unit = (
        (ex[list(hedges)] / ex[list(hedges)].rolling(VOL, min_periods=VOL).std())
        .mean(axis=1, skipna=False)
        .where(ex[stocks] < 0)
    )
    return -unit.rolling(21, min_periods=1).mean()


def share_below_cash(ex: pd.DataFrame) -> pd.Series:
    """Share of the assets that lost against cash over the last ten sessions."""
    g = growth(ex)
    r = g / g.shift(H) - 1
    return (r < 0).sum(axis=1) / r.notna().sum(axis=1).replace(0, np.nan)


def indicators(
    panel: Mapping[str, pd.DataFrame], ex: pd.DataFrame, fred: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """The eleven indicators before they become percentiles; ``fred`` holds what is visible at each close.

    Sign 4 comes back per fund, because its percentiles are taken per fund."""
    g = growth(ex)
    ten = g / g.shift(H) - 1
    gap = ten[CREDIT].sub(
        pd.DataFrame(
            {c: ten["IEF"] * DURATION[c] / DURATION["IEF"] for c in CREDIT},
            index=ten.index,
        )
    )
    one = pd.DataFrame(
        {
            "vix_curve": fred["VIXCLS"] / fred["VXVCLS"],
            "dollar": np.log(fred["DTWEXBGS"]).diff(H),
            "bills": (fred["DFF"] - fred["DTB3"]).diff(H),
            "baa": fred["BAA10Y"].diff(H),
            "credit_funds": -gap.mean(axis=1),
            "breadth": share_below_cash(ex[UNIVERSE]),
            "failed_hedges": failed_hedges(ex, "SPY", ["IEF", "GLD"]),
            "tips": fred["DFII10"].diff(H) - fred["T10YIE"].diff(H),
        }
    )
    return one, fund_indicators(panel)


def readings(
    one: pd.DataFrame, per_fund: Mapping[str, pd.DataFrame]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Percentiles of the eleven indicators, the five readings and their average (from the first day all exist)."""
    pct = pd.DataFrame({c: percentile_so_far(one[c]) for c in one})
    for name, frame in per_fund.items():
        pct[name] = frame.apply(percentile_so_far).mean(axis=1)
    pct = pct[INDICATORS]
    five = pd.DataFrame(
        {s: pct[names].mean(axis=1, skipna=False) for s, names in SIGNS.items()}
    )
    whole = five.notna().all(axis=1)
    return pct, five.where(whole), five.mean(axis=1, skipna=False).where(whole)


# --------------------------------------------------------------------------------- §5.5 gates
def switch(go: pd.Series, back: pd.Series) -> pd.Series:
    """True (in T-bills) from the close at which ``go`` is met to the close at which ``back`` is met."""
    a, b = go.to_numpy(bool), back.to_numpy(bool)
    out = np.zeros(len(a), bool)
    state = False
    for i in range(len(a)):
        state = (not b[i]) if state else bool(a[i])
        out[i] = state
    return pd.Series(out, index=go.index)


def vix_gate(curve: pd.Series, entry: int = 2, exit_: int = 5) -> pd.Series:
    """IDEA-089's rule. ``curve``: VIX over VIX3M as visible at the close."""
    up, down = (curve > 1).to_numpy(), (curve < 1).to_numpy()
    out = np.zeros(len(curve), bool)
    state, n_up, n_down = False, 0, 0
    for i in range(len(curve)):
        n_up = n_up + 1 if up[i] else 0
        n_down = n_down + 1 if down[i] else 0
        if not state and n_up >= entry:
            state = True
        elif state and n_down >= exit_:
            state = False
        out[i] = state
    return pd.Series(out, index=curve.index)


def pair_gate(curve: pd.Series, pct: pd.DataFrame) -> pd.Series:
    """The owner's pair: the curve inverted while the dollar's reading is in its top fifth."""
    both = pct[["vix_curve", "dollar"]].mean(axis=1, skipna=False)
    return switch((curve >= 1) & (pct["dollar"] >= OUT_AT), both < BACK_AT)


def five_gate(average: pd.Series) -> pd.Series:
    return switch(average >= OUT_AT, average < BACK_AT)


def spells(out: pd.Series) -> pd.DataFrame:
    """One row per alarm: row out, row back (−1 while open), closes out."""
    pos = np.flatnonzero(out.to_numpy(bool))
    rows = []
    if len(pos):
        for b in np.split(pos, np.flatnonzero(np.diff(pos) > 1) + 1):
            end = int(b[-1]) + 1
            rows.append((int(b[0]), end if end < len(out) else -1, len(b)))
    return pd.DataFrame(rows, columns=["on", "off", "sessions"])


# --------------------------------------------------------------------------------- §5.8 caught in time, and luck
def caught(out: np.ndarray, falls: Sequence[Fall]) -> np.ndarray:
    """For each squeeze: was the gate out at a close with at least half of the fall still ahead?"""
    return np.array([bool(out[f.in_time].any()) for f in falls], bool)


def judge(out: pd.Series, falls: Sequence[Fall]) -> pd.DataFrame:
    """Each alarm is in time, late (inside a fall, less than half ahead) or false."""
    rows = []
    for s in spells(out).itertuples():
        end = s.off if s.off >= 0 else len(out)
        kind, which = "false", -1
        for k, f in enumerate(falls):
            inside = np.arange(max(s.on, f.first), min(end - 1, f.low) + 1)
            if not len(inside):
                continue
            kind, which = ("in time" if np.isin(inside, f.in_time).any() else "late"), k
            if kind == "in time":
                break
        rows.append((s.on, s.off, s.sessions, kind, which))
    return pd.DataFrame(rows, columns=["on", "off", "sessions", "kind", "squeeze"])


def shifted_counts(
    out: np.ndarray, falls: Sequence[Fall], runs: int = 2000, seed: int = 0
) -> np.ndarray:
    """Squeezes caught when the alarms are moved along the calendar in a circle by at least 63 sessions."""
    rng = np.random.default_rng(seed)
    n = len(out)
    k = rng.integers(VOL, n - VOL + 1, size=runs)
    return np.array([caught(np.roll(out, int(s)), falls).sum() for s in k])


# --------------------------------------------------------------------------------- §6 power
def needed(n: int, luck: float, alpha: float) -> int | None:
    """Fewest of ``n`` squeezes a gate must catch for luck to explain it with a chance of at most ``alpha``."""
    for k in range(n + 1):
        if stats.binom.sf(k - 1, n, luck) <= alpha:
            return k
    return None


def prior_grid(mean: float = 0.40, sd: float = 0.12) -> tuple[np.ndarray, np.ndarray]:
    """Beta prior of the share of squeezes caught in time (plan §6)."""
    m = mean * (1 - mean) / sd**2 - 1
    g = np.linspace(0.001, 0.999, 1999)
    w = stats.beta.pdf(g, mean * m, (1 - mean) * m)
    return g, w / w.sum()


def pass_probability(
    n: int, luck: float, alpha: float, rate: float | None = None
) -> float:
    """Chance that the final run passes at a true ``rate``, or averaged over the prior."""
    k = needed(n, luck, alpha)
    if k is None:
        return 0.0
    if rate is not None:
        return float(stats.binom.sf(k - 1, n, rate))
    g, w = prior_grid()
    return float((stats.binom.sf(k - 1, n, g) * w).sum())
