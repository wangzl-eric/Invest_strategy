"""Build a test's research pack: stages (backfilled if missing) → notebook → report.

``build`` dispatches on the spec file: a ``signal.yaml`` (quick screen) or a
``condition.yaml`` (conditional screen, book base). For a quick screen: If its run has no
saved stages (screens recorded before WP-2.8), the stages are **backfilled by replay**:
the screen's computation is re-run at the recorded clock with no ledger row, and the
replayed scores and primary IC must match the recorded ``scores.parquet`` and
``signal_eval.json`` before anything is saved. The verdict, checks and BH-adjusted p
are taken from the recorded run, since they depend on the ledger as it stood then.

Every build of a spec that states a thesis (DX16) also runs its fail test
(``failtest.md`` / ``failtest.json`` beside the report) before the report is written, so
the report always links a fail test of its current thesis. The fail test only reads the
saved stages: it adds no trial and changes no verdict.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

from alpha_research.research_pack import notebook as nbk
from alpha_research.research_pack.capture import (
    replay_screen,
    screen_native,
    write_screen_stages,
)
from alpha_research.research_pack.report import manifest_rel, screen_report
from alpha_research.research_pack.stages import StageStore
from alpha_research.research_pack.withheld import is_withheld, pack_folder
from alpha_research.signals.spec import load_signal_manifest
from alpha_research.signals.store import load_scores, run_dir


def pack_failtest(
    spec_path: Path,
    thesis,
    *,
    run: Optional[str] = None,
    regime_loader: Optional[Callable] = None,
) -> Optional[str]:
    """Run the thesis fail test for a pack (DX16); its ``failtest.md``, or None without a thesis."""
    if thesis is None:
        return None
    from alpha_research.signals.failtest import run_failtest

    res = run_failtest(spec_path, run=run, loader=regime_loader)
    return res["test"]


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
        native=(
            screen_native(manifest, r.bundle, r.scores, r.eval_frames)
            if recorded["verdict"] == "PASS"
            else None
        ),
    )


def build(
    spec_path: Path,
    *,
    execute: bool = True,
    rebuild_stages: bool = False,
    regime_loader: Optional[Callable] = None,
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
    home = pack_folder(
        spec_path
    )  # outside git when the spec folder is marked WITHHELD.md
    home.mkdir(parents=True, exist_ok=True)
    paths = nbk.write(nbk.clean(nb), executed, spec_dir=home, run_dir=store.run_dir)
    failtest = pack_failtest(spec_path, manifest.thesis, regime_loader=regime_loader)
    report = screen_report(manifest, store, spec_dir=home, spec_home=spec_path.parent)
    return {
        "signal_id": manifest.signal_id,
        "fingerprint": rec["fingerprint"]["id"],
        "provenance": rec["provenance"],
        "notebook": str(paths["clean"]),
        "report": str(report),
        "failtest": failtest is not None,
        "executed": execute,
    }


def backfill_condition_stages(spec) -> Dict[str, Any]:
    """Replay a recorded conditional screen; save stages only if the battery matches."""
    from alpha_research.research_pack.condition_pack import (
        battery_of,
        condition_run_dir,
        replay_condition,
        write_condition_stages,
    )
    from alpha_research.research_pack.stages import _assert_json_close

    out = condition_run_dir(spec)
    recorded = json.loads((out / "condition_eval.json").read_text())
    r = replay_condition(spec, recorded["research_clock"])
    mine, theirs = battery_of(r.result), battery_of(recorded)
    common = sorted(set(mine) & set(theirs))
    try:
        _assert_json_close(
            {k: mine[k] for k in common},
            {k: theirs[k] for k in common},
            1e-9,
            path=spec.condition_id,
        )
    except AssertionError as exc:
        raise BackfillMismatch(f"replayed battery differs from the recorded run: {exc}")
    return write_condition_stages(
        out,
        spec,
        research_clock=pd.Timestamp(recorded["research_clock"]),
        bundle=r.bundle,
        traced=r.traced,
        parts=r.parts,
        result=r.result,
        verdict={k: recorded[k] for k in ("verdict", "checks", "fdr")},
        provenance="backfill-replay",
        note="stages rebuilt by replay; the conditional battery matched the recorded run exactly "
        f"({', '.join(common)})",
    )


def build_condition(
    spec_path: Path,
    *,
    execute: bool = True,
    rebuild_stages: bool = False,
    regime_loader: Optional[Callable] = None,
) -> Dict[str, Any]:
    from alpha_research.research_pack.condition_pack import (
        condition_notebook,
        condition_report,
        condition_run_dir,
    )
    from alpha_research.signals.condition import load_condition_spec

    spec_path = Path(spec_path)
    if is_withheld(
        spec_path.parent
    ):  # G262: screens only, so nothing is written by mistake
        raise ValueError(
            f"{spec_path.parent.name} holds WITHHELD.md: a condition pack is not supported for it"
        )
    spec = load_condition_spec(spec_path)
    store = StageStore(condition_run_dir(spec))
    if rebuild_stages or not (store.dir / "manifest.json").exists():
        backfill_condition_stages(spec)
    rec = store.manifest()
    spec_rel = f"{manifest_rel(spec_path.parent)}/{spec_path.name}"
    nb = condition_notebook(spec_rel, spec, rec)
    executed = nbk.execute(nb) if execute else None
    paths = nbk.write(
        nbk.clean(nb), executed, spec_dir=spec_path.parent, run_dir=store.run_dir
    )
    failtest = pack_failtest(spec_path, spec.thesis, regime_loader=regime_loader)
    report = condition_report(spec, store, spec_dir=spec_path.parent)
    return {
        "signal_id": spec.condition_id,
        "fingerprint": rec["fingerprint"]["id"],
        "provenance": rec["provenance"],
        "notebook": str(paths["clean"]),
        "report": str(report),
        "failtest": failtest is not None,
        "executed": execute,
    }


def spec_kind(spec_path: Path) -> str:
    path = Path(spec_path)
    if path.name == "signal.yaml":
        return "screen"
    if path.name == "condition.yaml":
        return "condition"
    if path.name == "manifest.yaml" and path.parent.parent.name == "pool":
        return "review"
    raise ValueError(
        f"{spec_path}: research packs are built from a signal.yaml, a condition.yaml or a "
        "pool manifest.yaml"
    )


def review_targets(spec_path: Path, run: Optional[str] = None) -> Dict[str, List[str]]:
    """A pool manifest's recorded review runs: ``{"runs": [...], "legacy": [...]}``."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.research_pack.review_pack import legacy_runs, recorded_runs

    sid = load_manifest(spec_path).strategy_id
    if run:
        return {"runs": [run], "legacy": []}
    return {"runs": recorded_runs(sid), "legacy": legacy_runs(sid)}


def _report_path(spec_path: Path, run: Optional[str]) -> Path:
    if spec_kind(spec_path) == "screen":
        return pack_folder(spec_path) / "report.md"
    if spec_kind(spec_path) != "review":
        return Path(spec_path).parent / "report.md"
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.research_pack.review_pack import pack_dir

    return pack_dir(load_manifest(spec_path).strategy_id, run) / "report.md"


def build_any(spec_path: Path, *, run: Optional[str] = None, **kw) -> Dict[str, Any]:
    """Build a pack; a rebuilt report keeps its post-hoc exploration addendum."""
    from alpha_research.research_pack.sync import (
        current_addendum,
        exploration_cells,
        splice_exploration,
        with_addendum,
    )

    kind = spec_kind(spec_path)
    if kind == "review" and not run:
        raise ValueError("a review pack is built per run: pass run=<run_id>")
    report = _report_path(spec_path, run)
    kept = current_addendum(report)
    explored = exploration_cells(report.parent / "notebook.ipynb")
    if kind == "review":
        from alpha_research.research_pack.review_pack import build_review

        out = build_review(run, **kw)
    else:
        out = (build if kind == "screen" else build_condition)(spec_path, **kw)
    if kept:
        report.write_text(with_addendum(report.read_text(), kept))
    from alpha_research.research_pack.home import (  # the card's one HTML report (G224, DX173)
        mdhtml,
    )

    mdhtml.refresh(
        report
    )  # after the addendum: the page must match the Markdown as it ends
    if explored:
        splice_exploration(report.parent / "notebook.ipynb", explored)
    return out


def check_any(spec_path: Path, *, run: Optional[str] = None, **kw) -> Dict[str, Any]:
    from alpha_research.research_pack.check import check_condition, check_screen

    kind = spec_kind(spec_path)
    if kind == "review":
        from alpha_research.research_pack.review_pack import check_review

        return check_review(run)
    return (check_screen if kind == "screen" else check_condition)(spec_path, **kw)


__all__ = [
    "BackfillMismatch",
    "backfill_condition_stages",
    "backfill_stages",
    "build",
    "build_any",
    "build_condition",
    "check_any",
    "pack_failtest",
    "review_targets",
    "spec_kind",
]
