"""Backtest strategies package.

The triple-barrier labeler and the strategy manifest schema. Signal definitions live in
``alpha_research.signals`` (signal contract, registry and evaluation battery, WP-2.1/2.2);
the legacy ``BaseSignal`` framework was removed in WP-2.2b.
"""
from alpha_research.backtests.strategies.labeling import TripleBarrierLabeler

__all__ = [
    "TripleBarrierLabeler",
]
