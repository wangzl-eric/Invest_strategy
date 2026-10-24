"""Re-export of the shared performance suite, which now lives in ``core.performance``.

Moved 2026-10-18 (dashboard plan A2) so the dashboard's account metrics and the
research backtests compute Sharpe / Sortino / Calmar / drawdown with the same code.
Import from ``core.performance`` in new code.
"""

from core.performance import (  # noqa: F401
    TRADING_DAYS,
    compute_performance_metrics,
    performance_headline,
)

__all__ = ["compute_performance_metrics", "performance_headline", "TRADING_DAYS"]
