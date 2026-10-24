"""Tests for Phase 0 bug fixes in the signal library.

Originally covered the critical/high bugs from the backtesting audit. The cases
that exercised the legacy ``backtests/builder.py`` and ``backtests/walkforward.py``
(bugs 1-3, 5, 7, 9-11) were removed together with those modules in WP-0.5a.
What remains tests ``backtests/strategies/signals.py``:

4. SignalBlender full-sample normalization (look-ahead)
6. No warmup period enforcement
8. No transaction costs in signal research
"""

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_prices(n=500, seed=42, tickers=None):
    """Generate synthetic price data."""
    rng = np.random.RandomState(seed)
    dates = pd.bdate_range("2020-01-01", periods=n)

    if tickers is None:
        close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
        return pd.DataFrame(
            {
                "open": close * (1 + rng.normal(0, 0.001, n)),
                "high": close * (1 + abs(rng.normal(0, 0.005, n))),
                "low": close * (1 - abs(rng.normal(0, 0.005, n))),
                "close": close,
                "volume": rng.randint(1000, 10000, n),
            },
            index=dates,
        )

    data = {}
    for ticker in tickers:
        close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
        data[ticker] = close
    return pd.DataFrame(data, index=dates)


# ===========================================================================
# Bug 4: SignalBlender look-ahead bias
# ===========================================================================


class TestBug4SignalBlenderLookAhead:
    def test_expanding_window_normalization(self):
        """Blended signal at time T should use only data up to T."""
        from alpha_research.backtests.strategies.signals import (
            MeanReversionSignal,
            MomentumSignal,
            SignalBlender,
        )

        prices = make_prices(500)
        prices_df = prices[["close"]]

        blender = SignalBlender(
            signals=[MomentumSignal(lookback=60, skip=21), MeanReversionSignal()],
            weights=[0.6, 0.4],
        )

        full_signal = blender.compute(prices_df)

        # Compute on truncated data (first 200 rows)
        truncated_signal = blender.compute(prices_df.iloc[:200])

        # The signal at row 199 should be the same whether computed on
        # full data or truncated data (expanding window uses only past data)
        # Allow small floating point tolerance
        if not pd.isna(full_signal.iloc[199]) and not pd.isna(
            truncated_signal.iloc[-1]
        ):
            np.testing.assert_allclose(
                full_signal.iloc[199],
                truncated_signal.iloc[-1],
                rtol=1e-10,
                err_msg="Expanding window should produce same value regardless of future data",
            )


# ===========================================================================
# Bug 6: Warmup period enforcement
# ===========================================================================


class TestBug6WarmupEnforcement:
    def test_momentum_signal_nan_during_warmup(self):
        """Signal should produce NaN during warmup period."""
        from alpha_research.backtests.strategies.signals import MomentumSignal

        prices = make_prices(300)
        sig = MomentumSignal(lookback=60, skip=5)
        result = sig.compute(prices[["close"]])

        # First `lookback - skip` rows should be NaN (proper warmup)
        warmup = 60 - 5
        assert (
            result.iloc[:warmup].isna().all()
        ), f"Signal should be NaN during warmup period (first {warmup} rows)"

    def test_mean_reversion_nan_during_warmup(self):
        """MeanReversionSignal should enforce full lookback warmup."""
        from alpha_research.backtests.strategies.signals import MeanReversionSignal

        prices = make_prices(200)
        sig = MeanReversionSignal(lookback=63)
        result = sig.compute(prices[["close"]])

        # First `lookback` rows should be NaN
        assert (
            result.iloc[: 63 - 1].isna().all()
        ), "MeanReversion should be NaN during warmup"


# ===========================================================================
# Bug 8: Transaction costs
# ===========================================================================


class TestBug8TransactionCosts:
    def test_signal_research_with_costs(self):
        """run_signal_research with cost_bps > 0 should reduce returns."""
        from alpha_research.backtests.strategies.signals import run_signal_research

        prices = make_prices(500)

        results_no_cost = run_signal_research(prices, cost_bps=0.0)
        results_with_cost = run_signal_research(prices, cost_bps=20.0)

        if len(results_no_cost) > 0 and len(results_with_cost) > 0:
            # Returns with costs should be lower
            for sig_name in results_no_cost["signal"].values:
                row_no = results_no_cost[results_no_cost["signal"] == sig_name].iloc[0]
                row_with = results_with_cost[
                    results_with_cost["signal"] == sig_name
                ].iloc[0]
                assert (
                    row_with["total_return"] <= row_no["total_return"]
                ), f"Signal {sig_name}: costs should reduce returns"

    # NOTE: the old `test_event_driven_engine_has_costs` (which exercised the
    # retired `event_driven.EventDrivenBacktester` skeleton) was removed when that
    # skeleton was superseded by the native engine. Its intent — commission and
    # slippage applied to fills — is covered by
    # tests/unit/test_native_engine.py::TestBroker.test_commission_charged and
    # ::test_slippage_worsens_fill_and_is_tracked.
