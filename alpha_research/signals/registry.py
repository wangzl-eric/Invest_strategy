"""Registries of PIT features and signal functions, plus score validation.

Two kinds of callables register here, and **every** registered one is covered
by the parametrised truncation-invariance test
(``tests/unit/test_signals_truncation.py``) — registration is how a function
opts into that guard, and :func:`load_builtin` imports every module under
``signals/features`` and ``signals/library`` so nothing can skip it.

* **Features** are pure frame functions ``fn(frame, **params) -> frame`` over
  one bundle field (``source = (kind, field)``), e.g. a trailing return of
  ``etf_bars.tr_index``. Pure means: output row *t* depends on input rows <= *t*.
* **Signals** follow D6: ``signal_fn(bundle, params) -> scores[date x instrument]``.

``example_params`` are small, fast parameters for the guard test, not defaults.
"""

from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Tuple

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.spec import SignalManifest


@dataclass(frozen=True)
class Registered:
    name: str
    fn: Callable[..., pd.DataFrame]
    example_params: Dict[str, Any] = field(default_factory=dict)
    source: Tuple[str, str] = ("etf_bars", "tr_index")  # features only
    inputs: Tuple[str, ...] = ("etf_bars",)  # signals: bundle kinds needed


_FEATURES: Dict[str, Registered] = {}
_SIGNALS: Dict[str, Registered] = {}


def _add(table: Dict[str, Registered], entry: Registered) -> None:
    existing = table.get(entry.name)
    if existing is not None and existing.fn is not entry.fn:
        raise ValueError(f"'{entry.name}' is already registered")
    table[entry.name] = entry


def feature(
    name: str,
    *,
    source: Tuple[str, str] = ("etf_bars", "tr_index"),
    example_params: Dict[str, Any] | None = None,
):
    """Register a pure feature ``fn(frame, **params)`` over ``source``."""

    def deco(fn):
        _add(_FEATURES, Registered(name, fn, dict(example_params or {}), source))
        return fn

    return deco


def signal(
    name: str,
    *,
    inputs: Tuple[str, ...] = ("etf_bars",),
    example_params: Dict[str, Any] | None = None,
):
    """Register a ``signal_fn(bundle, params)``."""

    def deco(fn):
        entry = Registered(name, fn, dict(example_params or {}), inputs=inputs)
        _add(_SIGNALS, entry)
        return fn

    return deco


def load_builtin() -> None:
    """Import every module of the built-in feature and signal packages."""
    for pkg_name in (
        "alpha_research.signals.features",
        "alpha_research.signals.library",
    ):
        pkg = importlib.import_module(pkg_name)
        for mod in pkgutil.iter_modules(pkg.__path__):
            importlib.import_module(f"{pkg_name}.{mod.name}")


def features() -> Dict[str, Registered]:
    load_builtin()
    return dict(_FEATURES)


def signals() -> Dict[str, Registered]:
    load_builtin()
    return dict(_SIGNALS)


def resolve_signal_fn(
    ref: str,
) -> Callable[[SignalBundle, Dict[str, Any]], pd.DataFrame]:
    """A registered signal name, or ``package.module:function``."""
    if ":" in ref:
        module_name, func_name = ref.split(":", 1)
        fn = getattr(importlib.import_module(module_name), func_name, None)
        if not callable(fn):
            raise ImportError(f"signal_fn '{ref}' did not resolve to a callable")
        return fn
    table = signals()
    if ref not in table:
        raise KeyError(f"unknown signal '{ref}'; registered: {sorted(table)}")
    return table[ref].fn


def compute_scores(manifest: SignalManifest, bundle: SignalBundle) -> pd.DataFrame:
    """Run the manifest's ``signal_fn`` on ``bundle`` and validate its output.

    The contract: a numeric ``date x instrument`` frame, dates sorted, unique
    and not after the research clock, instruments within the target universe.
    Columns are reindexed to the universe (an instrument with no score is NaN).
    """
    fn = resolve_signal_fn(manifest.signal_fn)
    scores = fn(bundle, dict(manifest.params))
    return validate_scores(scores, manifest.target_universe, bundle.research_clock)


def compute_ungated_scores(
    manifest: SignalManifest, bundle: SignalBundle
) -> pd.DataFrame:
    """The scores of a switch spec's ``switch.ungated`` (screen rule set 4, DX195), under
    the same contract as :func:`compute_scores`."""
    ungated = manifest.switch.ungated
    # its own capture: what it records stays out of the run's 02_features stage
    with trace.capture():
        scores = resolve_signal_fn(ungated.fn)(bundle, dict(ungated.params))
    return validate_scores(scores, manifest.target_universe, bundle.research_clock)


def validate_scores(
    scores: pd.DataFrame, universe, research_clock: pd.Timestamp
) -> pd.DataFrame:
    if not isinstance(scores, pd.DataFrame):
        raise TypeError(f"signal_fn must return a DataFrame, got {type(scores)}")
    if not isinstance(scores.index, pd.DatetimeIndex):
        raise TypeError("scores must have a DatetimeIndex")
    if not scores.index.is_monotonic_increasing or scores.index.has_duplicates:
        raise ValueError("scores index must be sorted and unique")
    if len(scores) and scores.index[-1] > research_clock:
        raise ValueError(
            f"scores extend past the research clock ({scores.index[-1].date()} > "
            f"{research_clock.date()}): the signal used data it could not have had"
        )
    extra = sorted(set(scores.columns) - set(universe))
    if extra:
        raise ValueError(f"scores have instruments outside target_universe: {extra}")
    out = scores.reindex(columns=list(universe)).astype(float)
    if np.isinf(out.to_numpy()).any():
        raise ValueError("scores contain inf")
    if out.notna().sum().sum() == 0:
        raise ValueError("scores are all NaN")
    return out


__all__ = [
    "Registered",
    "compute_scores",
    "compute_ungated_scores",
    "feature",
    "features",
    "load_builtin",
    "resolve_signal_fn",
    "signal",
    "signals",
    "validate_scores",
]
