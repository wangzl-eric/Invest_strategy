"""Record a signal's intermediate frames (WP-2.8, DX14): the ``02_features`` stage.

A ``signal_fn`` calls :func:`record` for the pieces worth seeing on the way to its
scores (a curve, a carry term, a regime probability). Outside :func:`capture` the call
is a no-op, so tracing never changes a score and costs nothing in a normal run::

    from alpha_research.signals import trace

    trace.record("carry", carry)          # inside a signal_fn

    with trace.capture() as traced:       # in the screen / the notebook
        scores = compute_scores(manifest, bundle)
    traced["carry"]                       # the frame as the signal saw it

Values are copied when recorded, so a later in-place edit inside the signal cannot
change what was captured.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, Optional

import pandas as pd

_ACTIVE: ContextVar[Optional[Dict[str, Any]]] = ContextVar("signal_trace", default=None)
_PREFIX: ContextVar[str] = ContextVar("signal_trace_prefix", default="")


def record(name: str, value: Any) -> None:
    """Keep ``value`` under ``name`` if a :func:`capture` is active; otherwise do nothing."""
    store = _ACTIVE.get()
    if store is None:
        return
    name = _PREFIX.get() + name
    if name in store:
        raise KeyError(f"trace name '{name}' recorded twice in one signal run")
    store[name] = (
        value.copy() if isinstance(value, (pd.DataFrame, pd.Series)) else value
    )


def active() -> bool:
    return _ACTIVE.get() is not None


@contextmanager
def capture() -> Iterator[Dict[str, Any]]:
    """Collect every :func:`record` made inside the block, in call order."""
    store: Dict[str, Any] = {}
    token = _ACTIVE.set(store)
    try:
        yield store
    finally:
        _ACTIVE.reset(token)


@contextmanager
def prefix(label: str) -> Iterator[None]:
    """Namespace every :func:`record` inside the block as ``<label>.<name>``.

    Used where two signals run in one capture (a conditional screen's base book and
    its conditioner), so the same library signal recorded twice cannot collide.
    """
    token = _PREFIX.set(f"{_PREFIX.get()}{label}.")
    try:
        yield
    finally:
        _PREFIX.reset(token)


__all__ = ["active", "capture", "prefix", "record"]
