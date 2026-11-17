"""The planted signal and regime as ``signal_fn``s (UP-8; deliberately not registered).

They read the ``planted`` block the harness puts in the bundle. To the screen they are
ordinary point-in-time signals: the score of day *t* is known at the close of *t* and the
simulated market responds afterwards (see ``plant.py``). They are not registered in
``alpha_research.signals.registry``, so ``signals list`` never shows them and no real spec
can name them by a short name.
"""

from __future__ import annotations

import pandas as pd

from alpha_research.signals.bundle import SignalBundle


def planted_score(bundle: SignalBundle, params) -> pd.DataFrame:
    """The planted score (``params['sign']`` flips it, for tests)."""
    return bundle.get("planted", "score") * float(params.get("sign", 1.0))


def planted_regime(bundle: SignalBundle, params) -> pd.DataFrame:
    """The planted regime flag (1 = the score is right), one ``REGIME`` column."""
    return bundle.get("planted", "regime")


__all__ = ["planted_regime", "planted_score"]
