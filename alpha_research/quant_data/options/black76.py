"""Black-76 pricing and implied volatility for options on futures (WP-1.2).

Everything is vectorised over NumPy arrays (scalars broadcast). Conventions:

* ``F`` futures (forward) price, ``K`` strike, ``T`` year fraction (ACT/365),
  ``r`` continuously compounded rate, ``sigma`` annualised volatility.
* ``cp`` is ``+1`` for a call and ``-1`` for a put (``"C"``/``"P"`` accepted).

European (Black 1976)::

    c = e^{-rT} [F N(d1) - K N(d2)],   p = e^{-rT} [K N(-d2) - F N(-d1)]
    d1 = (ln(F/K) + σ²T/2) / (σ√T),    d2 = d1 - σ√T

so put-call parity is ``c - p = e^{-rT} (F - K)``.

American (quarterly ES options) uses the Barone-Adesi & Whaley (1987) quadratic
approximation with cost of carry ``b = 0`` (a futures position costs nothing to
carry). Implied vol for American prices is found by *de-Americanising*: the
early-exercise premium (EEP) is estimated with BAW at the current vol guess,
subtracted, and the European price is inverted again (:func:`implied_vol`). For
the out-of-the-money options the features use, the EEP is a few hundredths of a
vol point, so three fixed-point passes converge to well under 1e-6.
"""

from __future__ import annotations

from typing import Union

import numpy as np
from scipy.special import ndtr

ArrayLike = Union[float, np.ndarray]

SIGMA_LO, SIGMA_HI = 1e-4, 5.0
#: Time value below this fraction of ``F`` has no vol information left at double
#: precision (a 1e-11 premium is reproduced by a wide range of vols). 4e-4 index
#: points at F = 4000, far below the 0.05 cabinet tick.
MIN_TIME_VALUE = 1e-7
_SQRT_2PI = np.sqrt(2.0 * np.pi)


def _cp(cp) -> np.ndarray:
    """``+1``/``-1`` from ``+1``/``-1`` or ``"C"``/``"P"``."""
    arr = np.asarray(cp)
    if arr.dtype.kind in "US" or arr.dtype == object:
        upper = np.char.upper(arr.astype(str))
        bad = ~np.isin(upper, ["C", "P"])
        if bad.any():
            raise ValueError("option type must be 'C' or 'P'")
        return np.where(upper == "C", 1.0, -1.0)
    out = np.asarray(arr, dtype=float)
    if not np.isin(out, [1.0, -1.0]).all():
        raise ValueError("cp must be +1 (call) or -1 (put)")
    return out


def _npdf(x: np.ndarray) -> np.ndarray:
    return np.exp(-0.5 * x * x) / _SQRT_2PI


def d1_d2(F: ArrayLike, K: ArrayLike, T: ArrayLike, sigma: ArrayLike):
    F, K, T, sigma = (np.asarray(a, dtype=float) for a in (F, K, T, sigma))
    vol = sigma * np.sqrt(T)
    d1 = (np.log(F / K) + 0.5 * vol * vol) / vol
    return d1, d1 - vol


def black76_price(F, K, T, r, sigma, cp) -> np.ndarray:
    """European option on a futures contract (Black 1976)."""
    s = _cp(cp)
    d1, d2 = d1_d2(F, K, T, sigma)
    df = np.exp(-np.asarray(r, dtype=float) * np.asarray(T, dtype=float))
    return df * s * (np.asarray(F) * ndtr(s * d1) - np.asarray(K) * ndtr(s * d2))


def black76_delta(F, K, T, sigma, cp) -> np.ndarray:
    """*Forward* (undiscounted) delta: ``N(d1)`` for a call, ``N(d1) - 1`` for a put.

    This is the delta FX/vol desks quote 25-delta strikes in; the spot (discounted)
    delta differs by ``e^{-rT}``, under 1% at the tenors used here.
    """
    s = _cp(cp)
    d1, _ = d1_d2(F, K, T, sigma)
    return s * ndtr(s * d1)


def black76_vega(F, K, T, r, sigma) -> np.ndarray:
    """dPrice/dσ (same for calls and puts)."""
    d1, _ = d1_d2(F, K, T, sigma)
    T = np.asarray(T, dtype=float)
    return (
        np.exp(-np.asarray(r, dtype=float) * T) * np.asarray(F) * _npdf(d1) * np.sqrt(T)
    )


# ---------------------------------------------------------------------------
# American: Barone-Adesi & Whaley (1987), b = 0
# ---------------------------------------------------------------------------


def _baw_critical(K, T, r, sigma, s, iters: int = 100, tol: float = 1e-9):
    """Critical futures price above (call) / below (put) which exercise is optimal.

    Newton iteration on the BAW boundary condition, seeded as in Haug (2007, §3.1.2).
    """
    vol = sigma * np.sqrt(T)
    disc = np.exp(-r * T)
    M = 2.0 * r / (sigma * sigma)
    k_ = 1.0 - disc
    root = np.sqrt(1.0 + 4.0 * M / k_)
    root_inf = np.sqrt(1.0 + 4.0 * M)
    q = np.where(s > 0, (1.0 + root) / 2.0, (1.0 - root) / 2.0)
    q_inf = np.where(s > 0, (1.0 + root_inf) / 2.0, (1.0 - root_inf) / 2.0)
    s_inf = K / (1.0 - 1.0 / q_inf)
    h = -2.0 * vol * K / np.where(s > 0, s_inf - K, K - s_inf)
    S = np.where(
        s > 0,
        K + (s_inf - K) * (1.0 - np.exp(h)),
        s_inf + (K - s_inf) * np.exp(h),
    )
    for _ in range(iters):
        d1 = (np.log(S / K) + 0.5 * vol * vol) / vol
        nd = ndtr(s * d1)
        euro = disc * s * (S * nd - K * ndtr(s * (d1 - vol)))
        a = 1.0 - disc * nd
        # Boundary: s(S - K) = euro + s * a * S / q
        f = s * (S - K) - euro - s * a * S / q
        fp = s - disc * s * nd - (s * a - disc * _npdf(d1) / vol) / q
        step = f / fp
        S_new = np.maximum(S - step, 1e-12)
        done = np.abs(S_new - S) <= tol * np.maximum(S, 1.0)
        S = S_new
        if done.all():
            break
    return S, q


def baw_price(F, K, T, r, sigma, cp) -> np.ndarray:
    """American option on a futures contract (Barone-Adesi & Whaley 1987, b = 0)."""
    s = _cp(cp)
    F, K, T, r, sigma = np.broadcast_arrays(
        *(np.asarray(a, dtype=float) for a in (F, K, T, r, sigma))
    )
    s = np.broadcast_to(s, F.shape)
    euro = black76_price(F, K, T, r, sigma, s)
    out = np.array(euro, dtype=float, copy=True)
    live = r > 0  # no early-exercise value at r <= 0 for an option on a future
    if not live.any():
        return out
    Fl, Kl, Tl, rl, sl, cpl = (a[live] for a in (F, K, T, r, sigma, s))
    S_crit, q = _baw_critical(Kl, Tl, rl, sl, cpl)
    vol = sl * np.sqrt(Tl)
    d1 = (np.log(S_crit / Kl) + 0.5 * vol * vol) / vol
    A = cpl * (S_crit / q) * (1.0 - np.exp(-rl * Tl) * ndtr(cpl * d1))
    early = A * (Fl / S_crit) ** q
    exercise = cpl * (Fl - Kl)
    exercised = cpl * (Fl - S_crit) >= 0
    out[live] = np.where(exercised, exercise, euro[live] + early)
    return out


# ---------------------------------------------------------------------------
# Implied volatility
# ---------------------------------------------------------------------------


def _implied_european(price, F, K, T, r, s, iters: int = 100, tol: float = 1e-10):
    """Safeguarded Newton (bisection fallback) on the Black-76 price."""
    lo = np.full(price.shape, SIGMA_LO)
    hi = np.full(price.shape, SIGMA_HI)
    sigma = np.full(price.shape, 0.2)
    for _ in range(iters):
        model = black76_price(F, K, T, r, sigma, s)
        diff = model - price
        hi = np.where(diff > 0, sigma, hi)
        lo = np.where(diff <= 0, sigma, lo)
        vega = black76_vega(F, K, T, r, sigma)
        with np.errstate(divide="ignore", invalid="ignore"):
            newton = sigma - diff / vega
        bisect = 0.5 * (lo + hi)
        ok = np.isfinite(newton) & (newton > lo) & (newton < hi)
        nxt = np.where(ok, newton, bisect)
        if (np.abs(nxt - sigma) < tol).all():
            sigma = nxt
            break
        sigma = nxt
    return sigma


def implied_vol(price, F, K, T, r, cp, american=False, passes: int = 3) -> np.ndarray:
    """Black-76 implied volatility; ``american`` rows are de-Americanised first.

    Returns NaN where no volatility in ``[SIGMA_LO, SIGMA_HI]`` reproduces the
    price: below the no-arbitrage lower bound (``e^{-rT}·max(s(F-K), 0)``), at or
    above the upper bound (``e^{-rT}·F`` for a call, ``e^{-rT}·K`` for a put), or
    with no time value left to invert (under ``MIN_TIME_VALUE · F``).
    """
    s = _cp(cp)
    price, F, K, T, r, s, american = np.broadcast_arrays(
        *(np.asarray(a, dtype=float) for a in (price, F, K, T, r, s)),
        np.asarray(american, dtype=bool),
    )
    price, F, K, T, r, s = (np.array(a, dtype=float) for a in (price, F, K, T, r, s))
    american = np.array(american, dtype=bool)
    disc = np.exp(-r * T)
    intrinsic = disc * np.maximum(s * (F - K), 0.0)
    upper = disc * np.where(s > 0, F, K)
    valid = (
        np.isfinite(price)
        & (T > 0)
        & (F > 0)
        & (K > 0)
        & (price - intrinsic > MIN_TIME_VALUE * F)
        & (price < upper)
    )
    out = np.full(price.shape, np.nan)
    if not valid.any():
        return out

    p, f, k, t, rr, ss, am = (a[valid] for a in (price, F, K, T, r, s, american))
    euro_price = p.copy()
    sigma = _implied_european(euro_price, f, k, t, rr, ss)
    if am.any():
        for _ in range(passes):
            eep = baw_price(
                f[am], k[am], t[am], rr[am], sigma[am], ss[am]
            ) - black76_price(f[am], k[am], t[am], rr[am], sigma[am], ss[am])
            euro_price[am] = p[am] - eep
            sigma[am] = _implied_european(
                euro_price[am], f[am], k[am], t[am], rr[am], ss[am]
            )
    # A de-Americanised price can fall below the European lower bound (deep ITM).
    lb = np.exp(-rr * t) * np.maximum(ss * (f - k), 0.0)
    bad = (euro_price <= lb) | (sigma <= SIGMA_LO * 1.01) | (sigma >= SIGMA_HI * 0.99)
    sigma[bad] = np.nan
    out[valid] = sigma
    return out


__all__ = [
    "MIN_TIME_VALUE",
    "SIGMA_HI",
    "SIGMA_LO",
    "baw_price",
    "black76_delta",
    "black76_price",
    "black76_vega",
    "d1_d2",
    "implied_vol",
]
