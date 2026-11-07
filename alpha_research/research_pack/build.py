"""Build a test's research pack: stages (backfilled if missing) → notebook → report.

``build`` takes a ``signal.yaml`` whose screen has been recorded. If its run has no
saved stages (screens recorded before WP-2.8), the stages are **backfilled by replay**:
the screen's computation is re-run at the recorded clock with no ledger row, and the
replayed scores and primary IC must match the recorded ``scores.parquet`` and
``signal_eval.json`` before anything is saved. The verdict, checks and BH-adjusted p
are taken from the recorded run, since they depend on the ledger as it stood then.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from alpha_research.research_pack import notebook as nbk
from alpha_research.research_pack.capture import replay_screen, write_screen_stages
from alpha_research.research_pack.report import manifest_rel, screen_report
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.spec import load_signal_manifest
from alpha_research.signals.store import load_scores, run_dir


class BackfillMismatch(RuntimeError):
    """The replay does not reproduce the recorded run, so no stages were written."""


def backfill_stages(manifest) -> Dict[str, Any]:
    out = run_dir(manifest)
    spec = json.loads((out / "spec.json").read_text())
    recorded = json.loads((out / "signal_eval.json").read_text())
    r = replay_screen(manifest, spec["research_clock"])
    saved = load_scores(manifest.signal_id, manifest.spec_hash())
    try:
        pd.testing.assert_frame_equal(
            r.scores,
            saved,
            check_freq=False,
            check_names=False,
            check_dtype=False,
            rtol=1e-9,
        )
    except AssertionError as exc:
        raise BackfillMismatch(
            f"{manifest.signal_id}: replayed scores differ from scores.parquet: {exc}"
        )
    for key in ("mean", "tstat"):
        a, b = r.battery["primary"].get(key), recorded["primary"].get(key)
        if (a is None) != (b is None) or (
            a is not None and not math.isclose(a, b, rel_tol=1e-9)
        ):
            raise BackfillMismatch(
                f"{manifest.signal_id}: replayed primary {key} {a} != recorded {b}"
            )
    return write_screen_stages(
        out,
        manifest,
        research_clock=pd.Timestamp(spec["research_clock"]),
        bundle=r.bundle,
        traced=r.traced,
        scores=r.scores,
        eval_frames=r.eval_frames,
        battery=r.battery,
        verdict={k: recorded[k] for k in ("verdict", "checks", "fdr")},
        provenance="backfill-replay",
        note="stages rebuilt by replay; scores and primary IC matched the recorded run exactly",
    )


def build(
    spec_path: Path, *, execute: bool = True, rebuild_stages: bool = False
) -> Dict[str, Any]:
    spec_path = Path(spec_path)
    manifest = load_signal_manifest(spec_path)
    store = StageStore(run_dir(manifest))
    if rebuild_stages or not (store.dir / "manifest.json").exists():
        backfill_stages(manifest)
    rec = store.manifest()
    spec_rel = f"{manifest_rel(spec_path.parent)}/{spec_path.name}"
    nb = nbk.screen_notebook(spec_rel, manifest, rec)
    executed = nbk.execute(nb) if execute else None
    paths = nbk.write(
        nbk.clean(nb), executed, spec_dir=spec_path.parent, run_dir=store.run_dir
    )
    report = screen_report(manifest, store, spec_dir=spec_path.parent)
    return {
        "signal_id": manifest.signal_id,
        "fingerprint": rec["fingerprint"]["id"],
        "provenance": rec["provenance"],
        "notebook": str(paths["clean"]),
        "report": str(report),
        "executed": execute,
    }


__all__ = ["BackfillMismatch", "backfill_stages", "build"]
