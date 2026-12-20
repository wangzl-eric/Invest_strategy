# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A).
"""G127's frozen book and judge for many histories at once, on arrays. A copy for speed, never a replacement.

``book.py`` stays the only code of the real run. ``parity.py`` holds this copy to it: weekly returns to 1e-9 and every check.
First axis = history. All histories share the dates on which each market starts, as the made-up worlds do.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Tuple

import numpy as np
from scipy.stats import norm
from worlds import INDEX, LIVE, NAMES, ROLLS, B

from alpha_research.backtests.stats.sharpe_tests import expected_max_z
from alpha_research.backtests.stats.spanning import newey_west_lags

DESIGN = B.load_design()
W = B.WEEKS
TRADES = ["stocks", "treasury", "farm", "silver", "gold", "energy"]
SERIES = ["stocks", "treasury", "basket", "farm", "silver", "gold", "energy"]


def _calendar() -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """Rows of the month-ends the book decides on, and the members of the basket and its parts there."""
    bp = DESIGN["instruments"]["basket"]
    assert list(DESIGN["trend"]["trades"]) == TRADES
    ends = B.month_ends(INDEX)
    at = INDEX.get_indexer(ends)
    ok = ((LIVE.cumsum(0) >= int(bp["min_weeks"])) & LIVE)[at]
    start = int(np.argmax(ok.sum(1) >= int(bp["min_markets"])))
    at, ok = at[start:], ok[start:]
    parts = {"basket": ok}
    for name, markets in bp["parts"].items():
        parts[name] = ok & np.isin(NAMES, list(markets))
    return at, parts


AT, MEMBERS = _calendar()


def basket(r: np.ndarray, members: np.ndarray) -> np.ndarray:
    """Equal amounts at each month-end, left to drift. ``r`` is histories x weeks x markets without NaN."""
    out, held, row = (
        np.full(r.shape[:2], np.nan),
        None,
        {int(t): i for i, t in enumerate(AT)},
    )
    for s in range(r.shape[1]):
        if held is not None:
            x = r[:, s]
            out[:, s] = (held * x).sum(1)
            held = held * (1.0 + x)
            held /= held.sum(1, keepdims=True)
        if s in row:
            live = members[row[s]].astype(float)
            held = np.tile(live / live.sum(), (len(r), 1)) if live.any() else None
    return out


def ewm_vol(x: np.ndarray, com: int) -> np.ndarray:
    """pandas' ``ewm(com, min_periods=com).std()`` down the weeks; columns may start late but have no holes."""
    f = 1.0 - 1.0 / (1.0 + com)
    out = np.full(x.shape, np.nan)
    for j in range(x.shape[2]):
        a = int(np.argmax(np.isfinite(x[0, :, j])))
        mean, cov = x[:, a, j].copy(), np.zeros(len(x))
        s1 = s2 = old = 1.0
        for s in range(a + 1, x.shape[1]):
            s1, s2, old = s1 * f, s2 * f * f, old * f
            y, before = x[:, s, j], mean
            mean = (old * before + y) / (old + 1.0)
            cov = (old * (cov + (before - mean) ** 2) + (y - mean) ** 2) / (old + 1.0)
            s1, s2, old = s1 + 1.0, s2 + 1.0, old + 1.0
            if s - a + 1 >= com:
                out[:, s, j] = np.sqrt(cov * s1 * s1 / (s1 * s1 - s2))
    return out


def trend_units(x: np.ndarray) -> np.ndarray:
    p = DESIGN["trend"]
    growth = (1.0 + np.nan_to_num(x)).cumprod(1)
    seen = np.isfinite(x[0]).cumsum(0)
    total = 0.0
    for k in map(int, p["lookbacks"]):
        sign = np.full(x.shape, np.nan)
        sign[:, k:] = np.sign(growth[:, k:] / growth[:, :-k] - 1.0)
        total = total + np.where(seen >= k, sign, np.nan)
    vol = ewm_vol(x, int(p["vol_com"])) * np.sqrt(W)
    raw = total / len(p["lookbacks"]) * 0.10 / vol
    live = np.isfinite(raw[0]).sum(1)
    return raw / np.where(live > 0, live, np.nan)[None, :, None]


def shrunk(x: np.ndarray) -> np.ndarray:
    """scikit-learn's Ledoit-Wolf covariance of each history, a year."""
    n, p = x.shape[1:]
    x = x - x.mean(1, keepdims=True)
    xx = np.einsum("hti,htj->hij", x, x)
    emp = xx / n
    mu = np.trace(emp, axis1=1, axis2=2) / p
    beta_ = np.einsum("hti,htj->h", x**2, x**2)
    delta_ = (xx**2).sum((1, 2)) / n**2
    beta = (beta_ / n - delta_) / (p * n)
    delta = (delta_ - 2.0 * mu * np.trace(emp, axis1=1, axis2=2) + p * mu**2) / p
    s = np.where(beta > 0, np.minimum(beta, delta) / delta, 0.0)
    return (
        (1 - s)[:, None, None] * emp + (s * mu)[:, None, None] * np.eye(p)
    ) * B.WEEKS


def equal_risk(cov: np.ndarray) -> np.ndarray:
    """``erc_weights`` with equal budgets, all histories until the slowest has settled."""
    n = cov.shape[1]
    d = np.einsum("hii->hi", cov)
    w = 1.0 / np.sqrt(d)
    w /= w.sum(1, keepdims=True)
    for _ in range(10_000):
        before = w.copy()
        for i in range(n):
            c = (cov[:, i] * w).sum(1) - d[:, i] * w[:, i]
            w[:, i] = (-c + np.sqrt(c * c + 4.0 * d[:, i] / n)) / (2.0 * d[:, i])
        if (np.abs(w - before).max(1) < 1e-12 * np.maximum(1.0, w.max(1))).all():
            break
    return w / w.sum(1, keepdims=True)


def targets(assets: np.ndarray, markets: np.ndarray) -> Tuple[np.ndarray, ...]:
    """Decision weeks, weights on SERIES, and the weekly sleeves."""
    c = DESIGN["combine"]
    r = np.nan_to_num(markets)
    x = np.concatenate(
        [assets, np.stack([basket(r, MEMBERS[n]) for n in SERIES[2:]], 2)], 2
    )
    cols = [SERIES.index(t) for t in TRADES]
    units = trend_units(x[:, :, cols])
    moved = units[:, :-1] * x[:, 1:][:, :, cols]
    trend = np.full(x.shape[:2], np.nan)
    trend[:, 1:] = np.where(
        np.isfinite(moved).any(2), np.nansum(np.nan_to_num(moved), 2), np.nan
    )
    sleeves = np.concatenate([x[:, :, :3], trend[:, :, None]], 2)
    whole = np.isfinite(sleeves[0]).all(1)
    window, least = int(c["cov_window"]), int(c["min_cov_obs"])
    when, weights = [], []
    for t in AT:
        rows = np.arange(max(0, t - window + 1), t + 1)
        past = rows[whole[rows]]
        live = np.isfinite(units[0, t])
        if len(past) < least or not live.any():
            continue
        e = equal_risk(shrunk(sleeves[:, past]))
        net = np.zeros((len(x), len(SERIES)))
        net[:, :3] += e[:, :3]
        for j, col in enumerate(cols):
            if live[j]:
                net[:, col] += e[:, 3] * units[:, t, j]
        held = np.flatnonzero((net != 0).any(0))
        good = rows[np.isfinite(x[0][rows][:, held]).all(1)]
        cov = shrunk(x[:, good][:, :, held])
        vol = np.sqrt(np.einsum("hi,hij,hj->h", net[:, held], cov, net[:, held]))
        k = np.minimum(
            float(c["vol_target"]) / vol, float(c["gross_max"]) / np.abs(net).sum(1)
        )
        when.append(int(t))
        weights.append(net * k[:, None])
    return np.array(when), np.stack(weights, 1), sleeves


def hold(
    assets: np.ndarray,
    markets: np.ndarray,
    when: np.ndarray,
    weights: np.ndarray,
    cost: np.ndarray,
) -> np.ndarray:
    """Weekly net return from the first trade on; ``cost`` is one number per history, the same on everything."""
    r = np.concatenate([assets, np.nan_to_num(markets)], 2)
    rolls = np.column_stack([np.zeros((r.shape[1], 2)), ROLLS])
    share = {n: m / np.maximum(m.sum(1, keepdims=True), 1) for n, m in MEMBERS.items()}
    pos = np.searchsorted(AT, when)
    aim = np.concatenate(
        [
            weights[:, :, :2],
            sum(
                weights[:, :, [j]] * share[n][pos][None]
                for j, n in enumerate(SERIES)
                if j > 1
            ),
        ],
        2,
    )
    trade = {
        int(t) + int(DESIGN["combine"]["trade_delay_weeks"]): i
        for i, t in enumerate(when)
    }
    v, out = np.zeros((len(r), r.shape[2])), []
    for s in range(min(trade), r.shape[1]):
        earned = (v * r[:, s]).sum(1)
        growth = 1.0 + earned - 2.0 * (np.abs(v) @ rolls[s]) * cost
        v = v * (1.0 + r[:, s]) / growth[:, None]
        if s in trade:
            new = aim[:, trade[s]]
            growth = growth * (1.0 - np.abs(new - v).sum(1) * cost)
            v = new.copy()
        out.append(growth - 1.0)
    return np.stack(out, 1)


def sharpe(x: np.ndarray) -> np.ndarray:
    return x.mean(1) / x.std(1, ddof=1) * np.sqrt(W)


def drawdown(x: np.ndarray) -> np.ndarray:
    nav = np.concatenate([np.ones((len(x), 1)), (1.0 + x).cumprod(1)], 1)
    return (nav / np.maximum.accumulate(nav, 1) - 1.0).min(1)


def psr(x: np.ndarray, star: float = 0.0) -> np.ndarray:
    n = x.shape[1]
    d = x - x.mean(1, keepdims=True)
    m2 = (d**2).mean(1)
    skew, kurt = (d**3).mean(1) / m2**1.5, (d**4).mean(1) / m2**2 - 3.0
    sr = x.mean(1) / x.std(1, ddof=1)
    se = np.sqrt((1 - skew * sr + (kurt + 2) / 4 * sr**2) / (n - 1))
    return norm.cdf((sr - star) / se)


def alpha_t(y: np.ndarray, *others: np.ndarray) -> np.ndarray:
    """t of the intercept with Newey-West errors, as ``spanning_alpha``."""
    x = np.stack([np.ones_like(y), *others], 2)
    inv = np.linalg.inv(np.einsum("hti,htj->hij", x, x))
    b = np.einsum("hij,htj,ht->hi", inv, x, y)
    u = x * (y - np.einsum("hti,hi->ht", x, b))[:, :, None]
    lags = newey_west_lags(y.shape[1])
    s = np.einsum("hti,htj->hij", u, u)
    for k in range(1, lags + 1):
        g = np.einsum("hti,htj->hij", u[:, k:], u[:, :-k])
        s += (1 - k / (lags + 1)) * (g + g.transpose(0, 2, 1))
    cov = inv @ s @ inv
    return b[:, 0] / np.sqrt(cov[:, 0, 0])


def run(assets: np.ndarray, markets: np.ndarray) -> Dict[str, np.ndarray]:
    """The frozen book on each history: net returns at one, two and three times the cost, equal mix, stocks, sleeves."""
    when, weights, sleeves = targets(assets, markets)
    side, h = float(DESIGN["costs"]["per_side"]), len(assets)
    three = [np.concatenate([a] * 3) for a in (assets, markets, weights)]
    net = hold(
        three[0], three[1], when, three[2], np.repeat([side, 2 * side, 3 * side], h)
    )
    flat = np.zeros_like(weights)
    flat[:, :, :3] = 1 / 3
    first = int(when[0]) + 1
    return {
        "net1": net[:h],
        "net2": net[h : 2 * h],
        "net3": net[2 * h :],
        "mix": hold(assets, markets, when, flat, np.full(h, side)),
        "stocks": assets[:, first:, 0],
        "sleeves": sleeves[:, first:],
    }


def judge(
    r: Mapping[str, np.ndarray], counts: Tuple[int, ...] = (1,)
) -> Dict[str, np.ndarray]:
    """Value of every check, and pass or not by tier and count, with the frozen lines."""
    q, x = DESIGN["judge"], r["net1"]
    n = x.shape[1]
    week = x.mean(1) / x.std(1, ddof=1)
    out: Dict[str, Any] = {
        "psr": psr(x),
        "sharpe": sharpe(x),
        "alpha_t": alpha_t(x, r["mix"], r["stocks"]),
        "sharpe_2x": sharpe(r["net2"]),
        "sharpe_3x": sharpe(r["net3"]),
        "max_drawdown": drawdown(x),
        "trend_sleeve": sharpe(r["sleeves"][:, :, 3]),
        "volatility": x.std(1, ddof=1) * np.sqrt(W),
    }
    common = (
        (out["psr"] >= q["min_psr"])
        & (out["sharpe"] >= q["standalone_sharpe_min"])
        & (out["alpha_t"] >= q["spanning_alpha_min_tstat"])
        & (out["sharpe_3x"] >= q["cost_3x_sharpe_min"])
        & (out["sharpe_2x"] > 0)
        & (out["max_drawdown"] >= q["max_drawdown"])
    )
    for count in counts:
        z = expected_max_z(count)
        out[f"dsr_{count}"] = psr(x, z / np.sqrt(n - 1))
        for tier in ("documented", "novel"):
            need = (
                z
                + norm.ppf(q["min_length_confidence"][tier])
                * np.sqrt(1 + 0.5 * week**2)
            ) / np.where(week > 0, week, np.nan)
            long_enough = np.nan_to_num(np.ceil(need**2), nan=1e6) <= n
            out[f"pass_{tier}_{count}"] = (
                common & (out[f"dsr_{count}"] >= q["min_dsr"][tier]) & long_enough
            )
    return out
