"""L3 signal layer (EXECUTION_PLAN.md v2 §3.3, D6, D9).

The research unit is a **signal**: a :class:`SignalManifest` (``signal.yaml``)
plus ``signal_fn(bundle, params) -> scores[date x instrument]``.

* :mod:`.spec`     — the manifest schema and its economic ``spec_hash``.
* :mod:`.bundle`   — availability-keyed lake frames cut at the research clock.
* :mod:`.registry` — PIT features and signal functions; score validation.
* :mod:`.store`    — scores under ``data/signal_runs/<id>/<spec_hash>/``.
* ``features/``, ``library/`` — built-in features and signals (all truncation-tested).
"""

from alpha_research.signals.bundle import SignalBundle, bundle_for, load_bundle
from alpha_research.signals.registry import (
    compute_scores,
    feature,
    features,
    resolve_signal_fn,
    signal,
    signals,
)
from alpha_research.signals.spec import (
    SignalInput,
    SignalManifest,
    load_signal_manifest,
)
from alpha_research.signals.store import load_scores, save_scores

__all__ = [
    "SignalBundle",
    "SignalInput",
    "SignalManifest",
    "bundle_for",
    "compute_scores",
    "feature",
    "features",
    "load_bundle",
    "load_scores",
    "load_signal_manifest",
    "resolve_signal_fn",
    "save_scores",
    "signal",
    "signals",
]
