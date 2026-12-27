"""Write a quick screen's stages, and replay one without touching the ledger.

:func:`write_screen_stages` is called by ``signals.screen`` after a recorded run (and by
the backfill after a replay). :func:`replay_screen` re-runs the same production code a
screen runs — load the bundle at the recorded clock, the signal under a trace, the
evaluation battery — and returns every intermediate. It writes nothing and records no
trial: it is what the notebook executes and what the backfill rebuilds stages from.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from alpha_research.research_pack.stages import StageStore, code_commit
from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle, bundle_for
from alpha_research.signals.evaluate import (
    adjusted_open,
    evaluate,
    held,
    long_only_book,
    positions,
    risk_free_daily,
    screen_rules_for,
)
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.spec import SignalManifest

PORTFOLIO_PREFIXES = ("portfolio_", "baseline_portfolio_")


def screen_native(
    manifest: SignalManifest,
    bundle: SignalBundle,
    scores: pd.DataFrame,
    eval_frames: Dict[str, Any],
    *,
    capital: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """A quick-screen PASS on the native engine at the first-live capital (DX14 item 7).

    Two books: the signal book exactly as screened (shorts allowed, so a short ETF leg
    shows up as ``short_weight_mean``: the account trades ETFs long-only, shorts go
    through futures) and the screen's long-only book (long-flat or top third), which the
    account could hold today. Diagnostic only: it never changes the verdict.
    """
    from alpha_research.research_pack.native import native_book

    if manifest.asset_class != "etf":
        # Integer-share ETF replay only; futures replay on the native engine needs the
        # UP-6 margin economics (F1/F2) and the micros sizing (F6).
        return None
    uni = list(manifest.target_universe)
    sc = scores.reindex(columns=uni)
    close = bundle.etf("tr_index").reindex(columns=uni)
    op = adjusted_open(bundle, uni)
    # the screen's own cash rate: 1/360 a session up to rule set 3, 1/252 from set 4
    rules = screen_rules_for(manifest)
    rf = risk_free_daily(bundle, close.index, days=rules.cash_days)
    ez = rules.zero_target == "full_exit"  # a zero target is zero, not rounding noise
    rb = manifest.rebalance_days
    lo_name, lo = long_only_book(sc, manifest.scope, len(uni), exact_zero=ez)
    signal = positions(sc, manifest.scope, manifest.kind, exact_zero=ez)
    books = {
        "signal": (held(signal, rb), True),
        lo_name: (held(lo, rb), False),
    }
    out: Dict[str, Any] = {}
    for name, (w, short) in books.items():
        vec = eval_frames.get(f"portfolio_{name}")
        out[name] = native_book(
            w,
            close,
            open_=op,
            rf_daily=rf,
            capital=capital,
            allow_short=short,
            vectorized_excess=None if vec is None else vec["net"],
        )
    return out


def native_items(native: Optional[Dict[str, Any]]) -> List[Tuple[str, str, Any]]:
    if not native:
        return []
    items: List[Tuple[str, str, Any]] = [
        ("05b_native", f"native_returns_{name}", n["returns"])
        for name, n in native.items()
    ]
    items.append(
        (
            "05b_native",
            "native",
            json.loads(
                json.dumps(
                    {k: n["summary"] for k, n in native.items()}, default=_default
                )
            ),
        )
    )
    return items


def screen_stage_items(
    *,
    bundle: SignalBundle,
    traced: Dict[str, Any],
    scores: pd.DataFrame,
    eval_frames: Dict[str, Any],
    battery: Dict[str, Any],
    verdict: Dict[str, Any],
    native: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str, Any]]:
    """The (stage, name, value) list for one screen, in pipeline order."""
    items: List[Tuple[str, str, Any]] = []
    for kind, fields in bundle.data.items():
        for f, frame in fields.items():
            items.append(("01_data", f"{kind}.{f}", frame))
    for name, value in traced.items():
        items.append(("02_features", name, value))
    items.append(("03_scores", "scores", scores))
    for name, value in eval_frames.items():
        stage = "05_portfolio" if name.startswith(PORTFOLIO_PREFIXES) else "04_eval"
        items.append((stage, name, value))
    items.append(("04_eval", "battery", battery))
    items += native_items(native)
    items.append(("06_verdict", "verdict", verdict))
    return items


def write_screen_stages(
    run_dir: Path,
    manifest: SignalManifest,
    *,
    research_clock: pd.Timestamp,
    bundle: SignalBundle,
    traced: Dict[str, Any],
    scores: pd.DataFrame,
    eval_frames: Dict[str, Any],
    battery: Dict[str, Any],
    verdict: Dict[str, Any],
    provenance: str,
    note: Optional[str] = None,
    native: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Save the stages under ``run_dir/stages``; returns the run fingerprint."""
    meta = {
        "test_type": "quick_screen",
        "signal_id": manifest.signal_id,
        "spec_hash": manifest.spec_hash(),
        "research_clock": str(pd.Timestamp(research_clock).date()),
        "provenance": provenance,  # screen | backfill-replay
        "code": code_commit(),
        "verification": _verification(bundle),
        **({"note": note} if note else {}),
    }
    items = screen_stage_items(
        bundle=bundle,
        traced=traced,
        scores=scores,
        eval_frames=eval_frames,
        battery=battery,
        verdict=verdict,
        native=native,
    )
    return StageStore(run_dir).write(items, meta=meta)


def _verification(bundle: SignalBundle) -> Dict[str, Any]:
    """The sign-off ids the research facade attached to each input frame."""
    out: Dict[str, Any] = {}
    for kind, fields in bundle.data.items():
        for frame in fields.values():
            v = frame.attrs.get("verification")
            if v is not None:
                out[kind] = v
                break
    return json.loads(json.dumps(out, default=str))


@dataclass
class ScreenReplay:
    manifest: SignalManifest
    bundle: SignalBundle
    traced: Dict[str, Any]
    scores: pd.DataFrame
    eval_frames: Dict[str, Any] = field(default_factory=dict)
    battery: Dict[str, Any] = field(default_factory=dict)


def replay_screen(
    manifest: SignalManifest,
    research_clock: str | pd.Timestamp,
    *,
    bundle: Optional[SignalBundle] = None,
    settings=None,
) -> ScreenReplay:
    """Re-run a screen's computation at ``research_clock``: no ledger row, no files."""
    clock = pd.Timestamp(research_clock).normalize()
    if bundle is None:
        bundle = bundle_for(manifest, research_clock=clock, settings=settings)
    else:
        bundle = bundle.truncate(clock)
    eval_frames: Dict[str, Any] = {}
    with trace.capture() as traced:
        scores = compute_scores(manifest, bundle)
    result = evaluate(manifest, bundle, scores, capture=eval_frames.__setitem__)
    battery = json.loads(json.dumps(result, default=_default))
    return ScreenReplay(manifest, bundle, dict(traced), scores, eval_frames, battery)


def _default(o: Any) -> Any:
    if isinstance(o, pd.Timestamp):
        return str(o.date())
    if hasattr(o, "item"):
        return o.item()
    return str(o)


__all__ = [
    "ScreenReplay",
    "native_items",
    "replay_screen",
    "screen_native",
    "screen_stage_items",
    "write_screen_stages",
]
