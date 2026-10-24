"""Known-answer tests for Black-76 / Barone-Adesi-Whaley pricing and implied vol."""

import numpy as np
import pytest

from alpha_research.quant_data.options.black76 import (
    baw_price,
    black76_delta,
    black76_price,
    black76_vega,
    implied_vol,
)


def _crr_american(F, K, T, r, sigma, cp, steps=2000):
    """Cox-Ross-Rubinstein tree for an American option on a future (independent check)."""
    dt = T / steps
    u = np.exp(sigma * np.sqrt(dt))
    d = 1.0 / u
    p = (1.0 - d) / (u - d)  # futures: zero drift under the risk-neutral measure
    disc = np.exp(-r * dt)
    f = F * u ** np.arange(steps, -1, -1) * d ** np.arange(0, steps + 1)
    v = np.maximum(cp * (f - K), 0.0)
    for _ in range(steps):
        f = f[:-1] * d
        v = np.maximum(disc * (p * v[:-1] + (1.0 - p) * v[1:]), cp * (f - K))
    return float(v[0])


class TestBlack76:
    def test_haug_reference_value(self):
        # Haug (2007), Black-76 example: F = K = 19, T = 0.75, r = 10%, σ = 28%.
        call = black76_price(19.0, 19.0, 0.75, 0.10, 0.28, "C")
        put = black76_price(19.0, 19.0, 0.75, 0.10, 0.28, "P")
        assert call == pytest.approx(1.7011, abs=5e-5)
        assert put == pytest.approx(1.7011, abs=5e-5)

    def test_hull_reference_value(self):
        # Hull, futures-option example: F = K = 20, T = 4/12, r = 9%, σ = 25% -> put 1.12.
        put = black76_price(20.0, 20.0, 4.0 / 12.0, 0.09, 0.25, -1)
        assert put == pytest.approx(1.1166, abs=5e-4)

    def test_put_call_parity(self):
        F = 4000.0
        K = np.linspace(3000, 5000, 41)
        for T in (0.02, 0.25, 1.0):
            for r in (0.0, 0.05):
                c = black76_price(F, K, T, r, 0.2, 1)
                p = black76_price(F, K, T, r, 0.2, -1)
                np.testing.assert_allclose(c - p, np.exp(-r * T) * (F - K), atol=1e-9)

    def test_delta_and_vega(self):
        F, K, T, r, s = 100.0, 105.0, 0.5, 0.03, 0.25
        call_delta = black76_delta(F, K, T, s, "C")
        put_delta = black76_delta(F, K, T, s, "P")
        assert call_delta - put_delta == pytest.approx(1.0)  # forward deltas
        h = 1e-5
        bump = (
            black76_price(F, K, T, r, s + h, 1) - black76_price(F, K, T, r, s - h, 1)
        ) / (2 * h)
        assert black76_vega(F, K, T, r, s) == pytest.approx(bump, rel=1e-6)

    def test_rejects_bad_option_type(self):
        with pytest.raises(ValueError):
            black76_price(100, 100, 1, 0, 0.2, "X")


class TestImpliedVol:
    def test_round_trip_grid(self):
        F = 4000.0
        K = np.array([2800, 3400, 3800, 4000, 4200, 4600, 5200], dtype=float)
        for T in (3 / 365, 0.08, 0.5, 1.0):
            for sigma in (0.08, 0.2, 0.6, 1.2):
                for cp in (1, -1):
                    price = black76_price(F, K, T, 0.04, sigma, cp)
                    iv = implied_vol(price, F, K, T, 0.04, cp)
                    # Far wings at tiny vol have no time value left: NaN is correct.
                    ok = np.isfinite(iv)
                    assert ok[3]  # at the money always inverts
                    np.testing.assert_allclose(iv[ok], sigma, rtol=1e-6)

    def test_nan_outside_no_arbitrage_bounds(self):
        F, K, T, r = 100.0, 90.0, 0.5, 0.05
        intrinsic = np.exp(-r * T) * (F - K)
        assert np.isnan(implied_vol(intrinsic - 0.01, F, K, T, r, "C"))
        assert np.isnan(implied_vol(np.exp(-r * T) * F, F, K, T, r, "C"))
        assert np.isnan(implied_vol(1.0, F, K, 0.0, r, "C"))
        assert np.isnan(implied_vol(np.nan, F, K, T, r, "C"))

    def test_american_round_trip(self):
        F = np.array([4000.0, 4000.0, 4000.0, 4000.0])
        K = np.array([3600.0, 3900.0, 4100.0, 4400.0])
        cp = np.array([-1, -1, 1, 1])
        for T in (0.1, 0.25, 0.75):
            for sigma in (0.12, 0.3):
                price = baw_price(F, K, T, 0.05, sigma, cp)
                iv = implied_vol(price, F, K, T, 0.05, cp, american=True)
                np.testing.assert_allclose(iv, sigma, atol=1e-6)

    def test_american_price_read_as_european_overstates_vol(self):
        price = baw_price(4000.0, 3800.0, 0.5, 0.05, 0.2, -1)
        euro_iv = implied_vol(price, 4000.0, 3800.0, 0.5, 0.05, -1)
        amer_iv = implied_vol(price, 4000.0, 3800.0, 0.5, 0.05, -1, american=True)
        assert euro_iv > amer_iv == pytest.approx(0.2, abs=1e-6)


class TestBaroneAdesiWhaley:
    @pytest.mark.parametrize(
        "F,K,T,r,sigma,cp",
        [
            (100, 100, 0.25, 0.08, 0.20, 1),
            (100, 110, 0.50, 0.08, 0.30, -1),
            (90, 100, 0.50, 0.05, 0.25, -1),
            (4000, 3800, 0.25, 0.05, 0.18, -1),
            (4000, 4200, 0.25, 0.05, 0.18, 1),
        ],
    )
    def test_against_binomial_tree(self, F, K, T, r, sigma, cp):
        baw = float(baw_price(F, K, T, r, sigma, cp))
        tree = _crr_american(F, K, T, r, sigma, cp)
        euro = float(black76_price(F, K, T, r, sigma, cp))
        assert baw >= euro
        assert baw == pytest.approx(tree, rel=5e-3)

    def test_no_early_exercise_without_rates(self):
        args = (4000.0, np.array([3500.0, 4000.0, 4500.0]), 0.5, 0.0, 0.2, -1)
        np.testing.assert_allclose(baw_price(*args), black76_price(*args), atol=1e-12)

    def test_deep_in_the_money_is_exercised(self):
        # A deep ITM put with high rates is worth its intrinsic value.
        price = float(baw_price(100.0, 200.0, 1.0, 0.10, 0.15, -1))
        assert price == pytest.approx(100.0, abs=1e-9)
