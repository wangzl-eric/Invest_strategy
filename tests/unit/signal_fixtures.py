"""Synthetic markets for the signal battery and screen tests (not a test module).

``market()`` builds a bundle whose ``futures_curve.carry`` frame holds, per
instrument, a *planted* score: the realised forward return of that instrument
plus noise. To a ``signal_fn`` it is just data known at *t* (the bundle says
so), which lets the tests check that the battery finds an edge that is there
and finds none in noise — without registering a look-ahead signal.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alpha_research.signals.bundle import SignalBundle

TICKERS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]


def market(
    n: int = 1600, edge: float = 1.0, seed: int = 3, h: int = 21
) -> SignalBundle:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2008-01-02", periods=n)
    rets = rng.normal(0.0002, 0.01, (n, len(TICKERS)))
    close = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), idx, TICKERS)
    gap = pd.DataFrame(rng.normal(0, 0.002, (n, len(TICKERS))), idx, TICKERS)
    open_ = close.shift(1).bfill() * np.exp(gap)
    tr = close / close.iloc[0]
    # forward open-to-open return the battery labels: t+1 open -> t+1+h open
    fwd = open_.shift(-(1 + h)) / open_.shift(-1) - 1.0
    noise = pd.DataFrame(rng.normal(0, 0.05, (n, len(TICKERS))), idx, TICKERS)
    planted = (edge * fwd.fillna(0.0) + noise).where(fwd.notna())
    bars = {
        "open": open_,
        "high": np.maximum(open_, close) * 1.001,
        "low": np.minimum(open_, close) * 0.999,
        "close": close,
        "volume": close * 0 + 1e6,
        "ret_total": close.pct_change(),
        "tr_index": tr,
    }
    dtb3 = pd.DataFrame({"DTB3": 2.0}, index=idx)
    return SignalBundle(
        research_clock=idx[-1],
        data={
            "etf_bars": bars,
            "fred": {"value": dtb3},
            "futures_curve": {"carry": planted},
        },
    )


def planted_signal(bundle: SignalBundle, params) -> pd.DataFrame:
    """``signal_fn`` returning the planted score (scaled by ``params['sign']``)."""
    return bundle.curve("carry") * params.get("sign", 1.0)


def regime_market(n: int = 1600, seed: int = 5, h: int = 21) -> SignalBundle:
    """``market()`` whose planted score is right in even months and inverted in odd ones.

    ``futures_curve.slope`` holds the regime flag (1 = even month), known at *t*: a
    conditioner that reads it gates the score off exactly when the score is wrong.
    """
    bundle = market(n=n, seed=seed, h=h)
    carry = bundle.curve("carry")
    even = pd.Series(carry.index.month % 2 == 0, index=carry.index)
    sign = even.map({True: 1.0, False: -1.0})
    flag = pd.DataFrame(
        {c: even.astype(float) for c in carry.columns}, index=carry.index
    )
    data = {k: dict(v) for k, v in bundle.data.items()}
    data["futures_curve"] = {"carry": carry.mul(sign, axis=0), "slope": flag}
    return SignalBundle(research_clock=bundle.research_clock, data=data)


def curve_field(bundle: SignalBundle, params) -> pd.DataFrame:
    """``signal_fn`` returning one ``futures_curve`` field (``params['field']``)."""
    return bundle.curve(params.get("field", "carry")) * params.get("sign", 1.0)


def cleared(spec, spec_path=None, *, hold=None):
    """A pre-check for ``spec`` (UP-15 Check A), as a fresh checker would write it.

    Recorded screens in tests pass this as ``precheck=`` — the rule stays on, the test
    just supplies a valid ``clear``. ``spec`` may be a SignalManifest / ConditionSpec or a
    spec file (then its sha256 is bound too). ``hold`` = checklist items to put on hold.
    """
    from pathlib import Path

    from alpha_research.signals.precheck import CHECKLIST, load_spec, make_precheck

    if isinstance(spec, (str, Path)):
        spec_path, spec = Path(spec), load_spec(spec)
    findings = [
        {
            "item": item,
            "result": "hold" if item in (hold or ()) else "ok",
            "detail": f"test fixture: {item}"
            + (
                ". Economically supported: yes, a known payer"
                if item == "economic_case"
                else ""
            ),
        }
        for item in CHECKLIST
    ]
    return make_precheck(
        spec,
        findings,
        checker_session="test-checker",
        commit="0" * 40,
        pushed=True,
        spec_path=spec_path,
    )
