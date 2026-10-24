"""Backtest strategies package.

Pure-pandas signal definitions (``BaseSignal`` subclasses + registry), the
triple-barrier labeler and the strategy manifest schema.
"""
from alpha_research.backtests.strategies.labeling import TripleBarrierLabeler
from alpha_research.backtests.strategies.signals import (
    BaseSignal,
    BollingerPositionSignal,
    CarrySignal,
    MACDSignal,
    MeanReversionSignal,
    MomentumSignal,
    RSISignal,
    SignalBlender,
    SMACrossoverSignal,
    VolatilitySignal,
    get_signal,
    list_signals,
    register,
    run_signal_research,
    run_signal_research_ml,
)

__all__ = [
    # Base classes
    "BaseSignal",
    # Signal classes
    "MomentumSignal",
    "CarrySignal",
    "MeanReversionSignal",
    "VolatilitySignal",
    "RSISignal",
    "MACDSignal",
    "SMACrossoverSignal",
    "BollingerPositionSignal",
    # Blending
    "SignalBlender",
    # Registry
    "register",
    "get_signal",
    "list_signals",
    # Research
    "run_signal_research",
    "run_signal_research_ml",
    # Labeling
    "TripleBarrierLabeler",
]
