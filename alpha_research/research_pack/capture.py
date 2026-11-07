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
from alpha_research.signals.evaluate import evaluate
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.spec import SignalManifest

PORTFOLIO_PREFIXES = ("portfolio_", "baseline_portfolio_")


def screen_stage_items(
    *,
    bundle: SignalBundle,
    traced: Dict[str, Any],
    scores: pd.DataFrame,
    eval_frames: Dict[str, Any],
    battery: Dict[str, Any],
    verdict: Dict[str, Any],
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


__all__ = ["ScreenReplay", "replay_screen", "screen_stage_items", "write_screen_stages"]
