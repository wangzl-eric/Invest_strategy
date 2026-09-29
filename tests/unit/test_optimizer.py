"""Unit tests for portfolio optimizer."""
import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio.optimizer import (
    OptimizationConfig,
    mean_variance_optimize,
    weights_from_alpha,
)


def has_cvxpy():
    """Check if cvxpy is installed."""
    try:
        import cvxpy  # noqa: F401 (availability probe)

        return True
    except ImportError:
        return False


skip_if_no_cvxpy = pytest.mark.skipif(not has_cvxpy(), reason="cvxpy not installed")


def _universe(n=12):
    """Toy n-asset problem (0.0004 variance, 0.0001 covariance).

    The default 0.10 weight cap can only be fully invested with n >= 10 assets.
    """
    assets = [f"A{i:02d}" for i in range(n)]
    expected_returns = pd.Series(np.linspace(0.0008, 0.0015, n), index=assets)
    cov = pd.DataFrame(0.0001 + 0.0003 * np.eye(n), index=assets, columns=assets)
    return assets, expected_returns, cov


# The returns fixtures have only 3-4 assets, too few for the default 0.10 cap.
SMALL_UNIVERSE_CFG = OptimizationConfig(max_weight=0.60, min_weight=-0.10)


class TestOptimizationConfig:
    """Tests for OptimizationConfig."""

    def test_default_config(self):
        """Test default optimization config."""
        cfg = OptimizationConfig()

        assert cfg.risk_aversion == 1.0
        assert cfg.turnover_aversion == 0.0
        assert cfg.max_weight == 0.10
        assert cfg.min_weight == -0.10
        assert cfg.target_gross is None

    def test_custom_config(self):
        """Test custom optimization config."""
        cfg = OptimizationConfig(
            risk_aversion=2.0,
            turnover_aversion=0.1,
            max_weight=0.20,
            min_weight=-0.20,
            target_gross=1.5,
        )

        assert cfg.risk_aversion == 2.0
        assert cfg.turnover_aversion == 0.1
        assert cfg.max_weight == 0.20
        assert cfg.min_weight == -0.20
        assert cfg.target_gross == 1.5


class TestMeanVarianceOptimize:
    """Tests for mean-variance optimization."""

    @pytest.mark.skipif(not has_cvxpy(), reason="cvxpy not installed")
    def test_basic_optimization(self):
        """Test basic mean-variance optimization."""
        assets, expected_returns, cov = _universe()

        weights = mean_variance_optimize(expected_returns=expected_returns, cov=cov)

        assert isinstance(weights, pd.Series)
        assert len(weights) == len(assets)
        assert all(asset in weights.index for asset in assets)
        # Weights should sum to 1 (or very close due to numerical precision)
        assert abs(weights.sum() - 1.0) < 1e-6
        # Weights should be within bounds
        assert all(weights >= -0.10)
        assert all(weights <= 0.10)

    @pytest.mark.skipif(not has_cvxpy(), reason="cvxpy not installed")
    def test_optimization_with_prev_weights(self):
        """Test optimization with previous weights (turnover penalty)."""
        assets, expected_returns, cov = _universe()
        prev_weights = pd.Series(1.0 / len(assets), index=assets)

        cfg = OptimizationConfig(turnover_aversion=0.5)
        weights = mean_variance_optimize(
            expected_returns=expected_returns,
            cov=cov,
            prev_weights=prev_weights,
            cfg=cfg,
        )

        assert isinstance(weights, pd.Series)
        assert abs(weights.sum() - 1.0) < 1e-6

    @pytest.mark.skipif(not has_cvxpy(), reason="cvxpy not installed")
    def test_optimization_with_target_gross(self):
        """Test optimization with target gross exposure constraint."""
        assets, expected_returns, cov = _universe()

        cfg = OptimizationConfig(target_gross=1.5)
        weights = mean_variance_optimize(
            expected_returns=expected_returns, cov=cov, cfg=cfg
        )

        assert isinstance(weights, pd.Series)
        gross_exposure = weights.abs().sum()
        assert gross_exposure <= 1.5 + 1e-6  # Allow small numerical error

    def test_infeasible_bounds_raise(self):
        """Weight caps that cannot sum to 1 raise a descriptive RuntimeError."""
        assets, expected_returns, cov = _universe(n=3)

        with pytest.raises(RuntimeError, match="infeasible"):
            mean_variance_optimize(expected_returns=expected_returns, cov=cov)

    def test_optimization_requires_cvxpy(self, monkeypatch):
        """Test that optimization requires cvxpy."""
        # This test would require mocking cvxpy import
        # For now, we assume cvxpy is available
        pass


class TestWeightsFromAlpha:
    """Tests for weights_from_alpha convenience function."""

    @pytest.mark.skipif(not has_cvxpy(), reason="cvxpy not installed")
    def test_weights_from_alpha_ledoit_wolf(self, sample_returns_df):
        """Test weights from alpha using Ledoit-Wolf covariance."""
        alpha = pd.Series([0.001, 0.0015, 0.0008], index=sample_returns_df.columns)

        weights = weights_from_alpha(
            alpha=alpha,
            returns=sample_returns_df,
            cov_method="ledoit_wolf",
            cfg=SMALL_UNIVERSE_CFG,
        )

        assert isinstance(weights, pd.Series)
        assert len(weights) == len(alpha)
        assert abs(weights.sum() - 1.0) < 1e-6

    @pytest.mark.skipif(not has_cvxpy(), reason="cvxpy not installed")
    def test_weights_from_alpha_sample_cov(self, sample_returns_df):
        """Test weights from alpha using sample covariance."""
        alpha = pd.Series([0.001, 0.0015, 0.0008], index=sample_returns_df.columns)

        weights = weights_from_alpha(
            alpha=alpha,
            returns=sample_returns_df,
            cov_method="sample",
            cfg=SMALL_UNIVERSE_CFG,
        )

        assert isinstance(weights, pd.Series)
        assert len(weights) == len(alpha)
        assert abs(weights.sum() - 1.0) < 1e-6

    def test_weights_from_alpha_invalid_method(self, sample_returns_df):
        """Test weights_from_alpha with invalid covariance method."""
        alpha = pd.Series([0.001, 0.0015, 0.0008], index=sample_returns_df.columns)

        with pytest.raises(ValueError, match="Unknown cov_method"):
            weights_from_alpha(
                alpha=alpha, returns=sample_returns_df, cov_method="invalid_method"
            )
