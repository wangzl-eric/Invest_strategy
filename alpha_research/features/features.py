"""Feature catalogue: names, categories and parameters of the legacy feature set.

Metadata only — the computation layer (``FeaturePipeline`` / ``compute_features``
and the per-feature ``compute_*`` helpers) was removed in WP-0.5c. The catalogue
is still listed by ``GET /api/research/features``; new features belong to the
signal contract (EXECUTION_PLAN.md, WP-2.1).
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class FeatureCategory(str, Enum):
    """Feature category classification."""

    MOMENTUM = "momentum"
    VALUE = "value"
    VOLATILITY = "volatility"
    CARRY = "carry"
    QUALITY = "quality"
    GROWTH = "growth"
    MACRO = "macro"


@dataclass
class FeatureDefinition:
    """Definition of a quantitative feature."""

    name: str
    category: FeatureCategory
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    required_data: List[str] = field(default_factory=list)  # e.g., ["close", "volume"]

    def __repr__(self):
        return f"FeatureDefinition({self.name}, {self.category.value})"


class FeatureRegistry:
    """Registry for all quantitative features."""

    # Predefined feature definitions
    FEATURES: Dict[str, FeatureDefinition] = {
        # Momentum Features
        "momentum_20d": FeatureDefinition(
            name="momentum_20d",
            category=FeatureCategory.MOMENTUM,
            description="20-day price momentum (return)",
            parameters={"period": 20},
            required_data=["close"],
        ),
        "momentum_60d": FeatureDefinition(
            name="momentum_60d",
            category=FeatureCategory.MOMENTUM,
            description="60-day price momentum (return)",
            parameters={"period": 60},
            required_data=["close"],
        ),
        "momentum_120d": FeatureDefinition(
            name="momentum_120d",
            category=FeatureCategory.MOMENTUM,
            description="120-day price momentum (return)",
            parameters={"period": 120},
            required_data=["close"],
        ),
        "momentum_252d": FeatureDefinition(
            name="momentum_252d",
            category=FeatureCategory.MOMENTUM,
            description="252-day (1 year) price momentum",
            parameters={"period": 252},
            required_data=["close"],
        ),
        "momentum_12_1": FeatureDefinition(
            name="momentum_12_1",
            category=FeatureCategory.MOMENTUM,
            description="12-month minus 1-month momentum (Jagadeesh & Titman)",
            parameters={"period_long": 252, "period_short": 21},
            required_data=["close"],
        ),
        # Volatility Features
        "volatility_20d": FeatureDefinition(
            name="volatility_20d",
            category=FeatureCategory.VOLATILITY,
            description="20-day realized volatility (annualized)",
            parameters={"period": 20, "annualize": True},
            required_data=["close"],
        ),
        "volatility_60d": FeatureDefinition(
            name="volatility_60d",
            category=FeatureCategory.VOLATILITY,
            description="60-day realized volatility (annualized)",
            parameters={"period": 60, "annualize": True},
            required_data=["close"],
        ),
        "volatility_252d": FeatureDefinition(
            name="volatility_252d",
            category=FeatureCategory.VOLATILITY,
            description="252-day realized volatility (annualized)",
            parameters={"period": 252, "annualize": True},
            required_data=["close"],
        ),
        # Value Features
        "price_to_sma_50": FeatureDefinition(
            name="price_to_sma_50",
            category=FeatureCategory.VALUE,
            description="Price relative to 50-day simple moving average",
            parameters={"period": 50},
            required_data=["close"],
        ),
        "price_to_sma_200": FeatureDefinition(
            name="price_to_sma_200",
            category=FeatureCategory.VALUE,
            description="Price relative to 200-day simple moving average",
            parameters={"period": 200},
            required_data=["close"],
        ),
        # Carry Features (for FX, bonds, commodities)
        "carry_1y": FeatureDefinition(
            name="carry_1y",
            category=FeatureCategory.CARRY,
            description="1-year forward minus spot (carry)",
            parameters={"period": 252},
            required_data=["close", "forward"],
        ),
        # Quality Features
        "sharpe_ratio_60d": FeatureDefinition(
            name="sharpe_ratio_60d",
            category=FeatureCategory.QUALITY,
            description="60-day Sharpe ratio (annualized)",
            parameters={"period": 60, "risk_free": 0.0},
            required_data=["close"],
        ),
        "sortino_ratio_60d": FeatureDefinition(
            name="sortino_ratio_60d",
            category=FeatureCategory.QUALITY,
            description="60-day Sortino ratio (annualized, downside deviation)",
            parameters={"period": 60, "risk_free": 0.0},
            required_data=["close"],
        ),
        # Drawdown Features
        "max_drawdown_60d": FeatureDefinition(
            name="max_drawdown_60d",
            category=FeatureCategory.VOLATILITY,
            description="Maximum drawdown over 60-day window",
            parameters={"period": 60},
            required_data=["close"],
        ),
        "max_drawdown_252d": FeatureDefinition(
            name="max_drawdown_252d",
            category=FeatureCategory.VOLATILITY,
            description="Maximum drawdown over 252-day window",
            parameters={"period": 252},
            required_data=["close"],
        ),
        # Technical Indicator Features
        "zscore_20": FeatureDefinition(
            name="zscore_20",
            category=FeatureCategory.VOLATILITY,
            description="20-day z-score for mean reversion",
            parameters={"period": 20},
            required_data=["close"],
        ),
        "zscore_60": FeatureDefinition(
            name="zscore_60",
            category=FeatureCategory.VOLATILITY,
            description="60-day z-score for mean reversion",
            parameters={"period": 60},
            required_data=["close"],
        ),
        "rsi_14": FeatureDefinition(
            name="rsi_14",
            category=FeatureCategory.MOMENTUM,
            description="14-day Relative Strength Index",
            parameters={"period": 14},
            required_data=["close"],
        ),
        "atr_14": FeatureDefinition(
            name="atr_14",
            category=FeatureCategory.VOLATILITY,
            description="14-day Average True Range",
            parameters={"period": 14},
            required_data=["high", "low", "close"],
        ),
        "macd": FeatureDefinition(
            name="macd",
            category=FeatureCategory.MOMENTUM,
            description="MACD (12, 26, 9)",
            parameters={"fast": 12, "slow": 26, "signal": 9},
            required_data=["close"],
        ),
        "bollinger_bands": FeatureDefinition(
            name="bollinger_bands",
            category=FeatureCategory.VOLATILITY,
            description="Bollinger Bands (20, 2)",
            parameters={"period": 20, "std": 2},
            required_data=["close"],
        ),
        "stochastic": FeatureDefinition(
            name="stochastic",
            category=FeatureCategory.MOMENTUM,
            description="Stochastic Oscillator (14, 3, 3)",
            parameters={"k_period": 14, "k_smooth": 3, "d_period": 3},
            required_data=["high", "low", "close"],
        ),
    }

    def __init__(self):
        self._custom_features: Dict[str, FeatureDefinition] = {}

    def register(self, feature: FeatureDefinition):
        """Register a custom feature."""
        self._custom_features[feature.name] = feature
        logger.info(f"Registered custom feature: {feature.name}")

    def get(self, name: str) -> Optional[FeatureDefinition]:
        """Get feature definition by name."""
        return self.FEATURES.get(name) or self._custom_features.get(name)

    def list_features(
        self, category: Optional[FeatureCategory] = None
    ) -> List[FeatureDefinition]:
        """List all features, optionally filtered by category."""
        all_features = {**self.FEATURES, **self._custom_features}
        if category:
            return [f for f in all_features.values() if f.category == category]
        return list(all_features.values())

    def get_required_data(self, feature_names: List[str]) -> List[str]:
        """Get combined required data fields for multiple features."""
        required = set()
        for name in feature_names:
            feat = self.get(name)
            if feat:
                required.update(feat.required_data)
        return list(required)


# Global feature registry instance
_feature_registry = FeatureRegistry()


def get_feature_registry() -> FeatureRegistry:
    """Get the global feature registry."""
    return _feature_registry
